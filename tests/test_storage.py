import os
import tempfile
import unittest

import aiosqlite

os.environ.setdefault("DB_PATH", ":memory:")

from app import storage


class PersistentActivityTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = storage.DB_PATH
        self.old_history = storage.MAX_HISTORY
        storage.DB_PATH = os.path.join(self.temp.name, "test.sqlite3")
        storage.MAX_HISTORY = 1
        async with aiosqlite.connect(storage.DB_PATH) as db:
            await db.executescript("CREATE TABLE tournaments(id INTEGER); CREATE TABLE tournament_entries(id INTEGER); CREATE TABLE tournament_missed(id INTEGER);")
        await storage.init_db()

    async def asyncTearDown(self):
        storage.DB_PATH = self.old_path
        storage.MAX_HISTORY = self.old_history
        self.temp.cleanup()

    async def test_activity_survives_message_history_pruning(self):
        for index in range(9):
            await storage.add_message(-100, 42, "player", "Игрок", "user", f"Сообщение {index}")
        stats = await storage.get_user_stats(-100, 42)
        self.assertEqual(stats["messages"], 9)
        top = await storage.get_top_users(-100)
        self.assertEqual(top[0][0], 42)
        self.assertEqual(top[0][3], 9)
        self.assertLessEqual(len(await storage.history(-100)), 3)
        async with aiosqlite.connect(storage.DB_PATH) as db:
            rows = await (await db.execute("SELECT name FROM sqlite_master WHERE type='table'")).fetchall()
        tables = {row[0] for row in rows}
        self.assertNotIn("tournaments", tables)
        self.assertNotIn("tournament_entries", tables)
        self.assertNotIn("tournament_missed", tables)
        self.assertIn("promo_alerts", tables)
        self.assertIn("promo_alert_deliveries", tables)
        self.assertIn("player_card_search_cache", tables)
        self.assertIn("player_cards", tables)
        self.assertIn("user_memory", tables)

    async def test_private_user_memory_is_isolated_and_cleared(self):
        await storage.save_user_memory(-100, 11, "Предпочитает H2H и быстрые ответы")
        await storage.save_user_memory(-100, 22, "Играет в VSA")
        self.assertEqual(await storage.get_user_memory(-100, 11), "Предпочитает H2H и быстрые ответы")
        self.assertEqual(await storage.get_user_memory(-100, 22), "Играет в VSA")
        self.assertEqual(len(await storage.user_history(-100, 11)), 0)
        await storage.clear_user_memory(-100, 11)
        self.assertEqual(await storage.get_user_memory(-100, 11), "")
        await storage.save_user_memory(-100, 22, "Играет в VSA")
        await storage.clear_chat(-100)
        self.assertEqual(await storage.get_user_memory(-100, 22), "")

    async def test_recent_promo_codes_use_last_seen_not_first_seen(self):
        await storage.save_promo_code("OLD_BUT_MENTIONED_AGAIN", "EA feed", "https://example.com/new")
        await storage.save_promo_code("STALE_CODE", "EA feed", "https://example.com/old")
        async with aiosqlite.connect(storage.DB_PATH) as db:
            await db.execute(
                "UPDATE promo_codes SET first_seen=datetime('now','-20 days'), "
                "last_seen=CURRENT_TIMESTAMP WHERE code=?",
                ("OLD_BUT_MENTIONED_AGAIN",),
            )
            await db.execute(
                "UPDATE promo_codes SET first_seen=CURRENT_TIMESTAMP, "
                "last_seen=datetime('now','-3 days') WHERE code=?",
                ("STALE_CODE",),
            )
            await db.commit()
        rows = await storage.get_recent_promo_codes(8)
        codes = [row[0] for row in rows]
        self.assertIn("OLD_BUT_MENTIONED_AGAIN", codes)
        self.assertNotIn("STALE_CODE", codes)
        self.assertTrue(all(len(row) == 5 for row in rows))

    async def test_clear_chat_resets_activity(self):
        await storage.add_message(-100, 7, "p", "Игрок", "user", "Привет")
        await storage.clear_chat(-100)
        self.assertEqual((await storage.get_user_stats(-100, 7))["messages"], 0)

    async def test_promo_alert_outbox_retries_per_group_without_duplicate_delivery(self):
        inserted = await storage.save_promo_code(
            "WINTER2026", "Google News", "https://example.com/code",
            alert_text="Новый промокод WINTER2026",
        )
        self.assertTrue(inserted)
        self.assertEqual(
            await storage.get_pending_promo_alerts(),
            [("WINTER2026", "Новый промокод WINTER2026")],
        )

        await storage.enqueue_promo_alert_deliveries("WINTER2026", [-100, -200])
        pending = await storage.get_pending_promo_alert_deliveries("WINTER2026")
        self.assertEqual(set(pending), {-100, -200})

        await storage.mark_promo_alert_delivery_sent("WINTER2026", -100)
        await storage.finalize_promo_alert_if_delivered("WINTER2026")
        self.assertEqual(
            await storage.get_pending_promo_alert_deliveries("WINTER2026"),
            [-200],
        )
        self.assertEqual(len(await storage.get_pending_promo_alerts()), 1)

        await storage.mark_promo_alert_delivery_failed("WINTER2026", -200, "Telegram timeout")
        await storage.mark_promo_alert_delivery_sent("WINTER2026", -200)
        await storage.finalize_promo_alert_if_delivered("WINTER2026")
        self.assertEqual(await storage.get_pending_promo_alerts(), [])
        async with aiosqlite.connect(storage.DB_PATH) as db:
            row = await (await db.execute(
                "SELECT status,attempts,last_error FROM promo_alert_deliveries WHERE code=? AND chat_id=?",
                ("WINTER2026", -200),
            )).fetchone()
        self.assertEqual(row, ("sent", 1, ""))


if __name__ == "__main__":
    unittest.main()
