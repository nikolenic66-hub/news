import os
import tempfile
import time
import unittest

os.environ.setdefault("DB_PATH", ":memory:")
from unittest.mock import AsyncMock, patch

import aiosqlite
from app import renderz
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

from app.renderz import (
    _detail_fields,
    compare_player_context,
    _extract_search_query,
    _format_card,
    _player_links,
    _transliterate_name_token,
    is_player_data_question,
    is_verified_player_context,
    secondary_player_search,
)


class RenderZParsingTests(unittest.IsolatedAsyncioTestCase):
    def test_player_list_extracts_ovr_and_group_stats(self):
        html = """
        <a href="/player/30924202-essien">
          124 CDM Essien Essien CM 147 PAC 131 SHO 136 PAS
          144 DRI 153 DEF 151 PHY
        </a>
        <a href="/player/30924202-essien">124 CDM Essien 13.3B</a>
        """
        cards = _player_links(html, "Essien")
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["ovr"], 124)
        self.assertEqual(cards[0]["position"], "CDM")
        self.assertEqual(cards[0]["PAC"], 147)
        self.assertEqual(cards[0]["PHY"], 151)
        self.assertEqual(cards[0]["market_price"], "13.3B")
        self.assertEqual(cards[0]["url"], "https://renderz.app/player/30924202-essien")

    def test_search_rejects_unmatched_page_rows(self):
        html = '<a href="/player/30924202-essien">124 CDM Essien 147 PAC</a>'
        self.assertEqual(_player_links(html, "Messi"), [])

    def test_search_requires_complete_name_tokens(self):
        html = """
        <a href="/player/1-haaland">115 ST Erling Haaland 160 PAC</a>
        <a href="/player/2-ham">115 ST Ham 150 PAC</a>
        """
        self.assertEqual([card["url"] for card in _player_links(html, "Haaland")],
                         ["https://renderz.app/player/1-haaland"])
        self.assertEqual(_player_links(html, "land"), [])

    def test_search_supports_multiword_and_accented_names(self):
        html = """
        <a href="/player/1-van-dijk">120 CB Virgil van Dijk 130 DEF</a>
        <a href="/player/2-ribery">118 LW Franck Ribéry 160 PAC</a>
        """
        self.assertEqual(len(_player_links(html, "van Dijk")), 1)
        self.assertEqual(len(_player_links(html, "Ribery")), 1)

    def test_ovr_without_player_name_does_not_return_random_cards(self):
        html = '<a href="/player/1-haaland">115 ST Haaland 160 PAC</a>'
        self.assertEqual(_player_links(html, "115"), [])

    def test_russian_name_fallback_transliterates(self):
        self.assertEqual(_transliterate_name_token("Фоден"), "foden")
        self.assertEqual(_transliterate_name_token("Мусиала"), "musiala")
        self.assertEqual(_transliterate_name_token("Haaland"), "Haaland")

    def test_search_filters_exact_requested_ovr(self):
        html = """
        <a href="/player/1-haaland">115 ST Haaland 160 PAC 155 SHO</a>
        <a href="/player/2-haaland">118 ST Haaland 163 PAC 159 SHO</a>
        """
        cards = _player_links(html, "Haaland 115")
        self.assertEqual([card["ovr"] for card in cards], [115])

    def test_detail_page_reads_visible_player_fields(self):
        html = """
        <h1>Michaël Essien — 124 OVR · FC Mobile</h1>
        <div>NATION/REGION Ghana</div>
        <div>Height 5'10" (177 cm) Weight 80 kg</div>
        <div>Work Rate (ATT) / Work Rate (DEF) Medium/High</div>
        <div>Like Dislike Stellar Icons Player</div>
        <div>Skill Moves (3) ★★★</div>
        <div>STRONG FOOT / WEAK FOOT RIGHT / (4) ★★★★</div>
        <div>Relentless Level 1 Anticipate Level 2</div>
        <div>Added on 11/18/2026</div>
        """
        data = _detail_fields(html)
        self.assertEqual(data["name"], "Michaël Essien")
        self.assertEqual(data["ovr"], 124)
        self.assertEqual(data["nation"], "Ghana")
        self.assertEqual(data["weight"], "80 kg")
        self.assertEqual(data["work_rate"], "Medium/High")
        self.assertIn("Relentless", data["playstyles"])
        self.assertEqual(data["program"], "Stellar Icons")
        self.assertEqual(data["skill_moves"], "3")
        self.assertEqual(data["strong_foot"], "RIGHT / weak 4")

    def test_query_extraction_and_question_detection(self):
        self.assertEqual(_extract_search_query("Какой OVR у Месси?"), "Месси")
        self.assertEqual(_extract_search_query("Сравни Месси и Роналду"), "Месси и Роналду")
        self.assertEqual(_extract_search_query("Compare Messi vs Ronaldo"), "Messi vs Ronaldo")
        self.assertTrue(is_player_data_question("Сколько OVR у Haaland?"))
        self.assertTrue(is_player_data_question("Messi 115"))
        self.assertTrue(is_player_data_question("Salah stats"))
        self.assertTrue(is_player_data_question("Essien 124"))
        self.assertTrue(is_player_data_question("Foden stats"))
        self.assertTrue(is_player_data_question("Kvaratskhelia player card"))
        self.assertFalse(is_player_data_question("Кто выиграл матч вчера?"))

    def test_player_context_verification_requires_parsed_card_marker(self):
        self.assertTrue(is_verified_player_context(
            "ПРОВЕРЕННЫЕ ДАННЫЕ КАРТОЧЕК RENDERZ (время получения — 2026-11-24 UTC)"
        ))
        self.assertFalse(is_verified_player_context(
            "ДАННЫЕ RENDERZ: по запросу «Messi» карточка не найдена"
        ))
        self.assertFalse(is_verified_player_context(""))
        self.assertFalse(is_verified_player_context(
            "RenderZ вернул ошибку, вот примерная карточка"
        ))

    def test_format_does_not_invent_missing_fields(self):
        card = {"label": "124 CDM Essien", "ovr": 124, "position": "CDM",
                "url": "https://renderz.app/player/30924202-essien"}
        result = _format_card(card)
        self.assertIn("124 OVR", result)
        self.assertNotIn("PAC", result)
        self.assertNotIn("цена", result.casefold())

    async def test_persistent_player_cache_survives_restart_window_and_expires(self):
        with tempfile.TemporaryDirectory() as directory:
            old_path = renderz.DB_PATH
            renderz.DB_PATH = os.path.join(directory, "players.sqlite3")
            try:
                async with aiosqlite.connect(renderz.DB_PATH) as db:
                    await db.execute(
                        "CREATE TABLE player_card_search_cache("
                        "cache_key TEXT PRIMARY KEY,context TEXT NOT NULL,fetched_at REAL NOT NULL)"
                    )
                    await db.commit()

                context = "ПРОВЕРЕННЫЕ ДАННЫЕ КАРТОЧЕК RENDERZ — Messi 115 OVR"
                await renderz._save_persistent_cache("messi", context)
                self.assertEqual(await renderz._load_persistent_cache("messi"), context)

                async with aiosqlite.connect(renderz.DB_PATH) as db:
                    await db.execute(
                        "UPDATE player_card_search_cache SET fetched_at=? WHERE cache_key=?",
                        (time.time() - renderz.CACHE_TTL - 1, "messi"),
                    )
                    await db.commit()
                self.assertIsNone(await renderz._load_persistent_cache("messi"))
            finally:
                renderz.DB_PATH = old_path

    async def test_structured_player_card_cache_matches_name_and_exact_ovr(self):
        with tempfile.TemporaryDirectory() as directory:
            old_path = renderz.DB_PATH
            renderz.DB_PATH = os.path.join(directory, "cards.sqlite3")
            try:
                async with aiosqlite.connect(renderz.DB_PATH) as db:
                    await db.execute(
                        "CREATE TABLE player_cards("
                        "card_url TEXT PRIMARY KEY,player_name TEXT NOT NULL,ovr INTEGER NOT NULL,"
                        "position TEXT NOT NULL,card_json TEXT NOT NULL,detail_json TEXT NOT NULL,"
                        "fetched_at REAL NOT NULL)"
                    )
                    await db.commit()

                card = {
                    "url": "https://renderz.app/player/1-messi",
                    "label": "115 ST Lionel Messi 150 PAC",
                    "ovr": 115,
                    "position": "ST",
                    "PAC": 150,
                }
                detail = {"name": "Lionel Messi", "program": "Icons"}
                await renderz._save_player_card(card, detail)

                matches = await renderz._load_cached_cards("Messi 115")
                self.assertEqual(len(matches), 1)
                self.assertEqual(matches[0]["card"]["ovr"], 115)
                self.assertEqual(matches[0]["detail"]["program"], "Icons")
                self.assertEqual(await renderz._load_cached_cards("Messi 117"), [])
                self.assertEqual(await renderz._load_cached_cards("Ronaldo"), [])
            finally:
                renderz.DB_PATH = old_path

    async def test_comparison_uses_only_common_verified_fields(self):
        cards = {
            "Messi": [{
                "card": {"url":"https://renderz.app/player/messi","label":"115 RW Messi","ovr":115,"position":"RW","PAC":140,"SHO":150,"PAS":160},
                "detail": {"name":"Lionel Messi","program":"Icons"},
                "fetched_at": time.time(),
            }],
            "Ronaldo": [{
                "card": {"url":"https://renderz.app/player/ronaldo","label":"116 ST Ronaldo","ovr":116,"position":"ST","PAC":145,"SHO":155,"DEF":80},
                "detail": {"name":"Cristiano Ronaldo","program":"Icons"},
                "fetched_at": time.time(),
            }],
        }
        async def fake_cards(name):
            return cards.get(name, [])
        with patch.object(renderz, "player_context", new=AsyncMock(return_value="verified")), \
             patch.object(renderz, "_load_cached_cards", new=AsyncMock(side_effect=fake_cards)):
            result = await compare_player_context("Compare Messi vs Ronaldo H2H", object())
        self.assertIn("115 OVR", result)
        self.assertIn("116 OVR", result)
        self.assertIn("PAC: 140 против 145", result)
        self.assertNotIn("DEF:", result)
        self.assertIn("разница", result)
        self.assertIn("режим H2H", result)
        self.assertIn("Ориентировочная оценка", result)

    async def test_van_dijk_common_russian_spelling_matches_renderz(self):
        query = "дейк"
        renderz._cache.pop(query, None)
        list_html = '<a href="/player/1-van-dijk">120 CB Virgil van Dijk 130 DEF</a>'
        detail_html = "<html><body>Player detail</body></html>"
        fetch_page = AsyncMock(side_effect=[list_html] * renderz.MAX_SEARCH_PAGES + [detail_html])
        try:
            self.assertEqual(_extract_search_query("Дейк stats"), "Дейк")
            self.assertTrue(is_player_data_question("Дейк stats"))
            self.assertEqual(
                _player_links(list_html, "Dijk")[0]["url"],
                "https://renderz.app/player/1-van-dijk",
            )
            with patch("app.renderz._get_page", fetch_page):
                result = await renderz.player_context("Дейк stats", object())
            self.assertTrue(is_verified_player_context(result), result)
            self.assertIn("Virgil van Dijk", result)
            self.assertEqual(fetch_page.await_count, renderz.MAX_SEARCH_PAGES + 1)
            self.assertEqual(fetch_page.await_args_list[0].args[1], renderz.PLAYERS_URL)
        finally:
            renderz._cache.pop(query, None)

    async def test_multi_player_search_fetches_each_list_page_once(self):
        query = "messi vs ronaldo"
        renderz._cache.pop(query, None)
        list_html = """
        <a href="/player/1-messi">115 ST Lionel Messi 150 PAC</a>
        <a href="/player/2-ronaldo">116 ST Cristiano Ronaldo 151 PAC</a>
        """
        detail_html = "<html><body>Player detail</body></html>"
        fetch_page = AsyncMock(side_effect=[list_html, detail_html, detail_html])
        try:
            with patch("app.renderz._get_page", fetch_page):
                result = await renderz.player_context("Compare Messi vs Ronaldo", object())
            self.assertTrue(is_verified_player_context(result))
            self.assertIn("Lionel Messi", result)
            self.assertIn("Cristiano Ronaldo", result)
            self.assertEqual(fetch_page.await_count, 3)
            self.assertEqual(fetch_page.await_args_list[0].args[1], renderz.PLAYERS_URL)
        finally:
            renderz._cache.pop(query, None)

    async def test_secondary_search_excludes_stale_undated_and_future_publications(self):
        from unittest.mock import AsyncMock

        now = datetime.now(timezone.utc)
        recent = format_datetime(now - timedelta(hours=2))
        stale = format_datetime(now - timedelta(days=10))
        future = format_datetime(now + timedelta(hours=3))
        response = AsyncMock()
        response.text = f"""<rss><channel>
        <item><title>Fresh card news</title><link>https://example.com/fresh</link><description>Fresh</description><pubDate>{recent}</pubDate></item>
        <item><title>Old card news</title><link>https://example.com/stale</link><description>Old</description><pubDate>{stale}</pubDate></item>
        <item><title>Undated card news</title><link>https://example.com/undated</link><description>Unknown date</description></item>
        <item><title>Future card news</title><link>https://example.com/future</link><description>Future</description><pubDate>{future}</pubDate></item>
        </channel></rss>"""
        response.raise_for_status = lambda: None
        client = AsyncMock()
        client.get = AsyncMock(return_value=response)

        result = await secondary_player_search("OVR Messi card", client)
        self.assertIn("https://example.com/fresh", result)
        self.assertNotIn("https://example.com/stale", result)
        self.assertNotIn("https://example.com/undated", result)
        self.assertNotIn("https://example.com/future", result)
        self.assertFalse(is_verified_player_context(result))

    async def test_secondary_search_returns_publication_links_without_verified_stats(self):
        from unittest.mock import AsyncMock

        response = AsyncMock()
        recent = format_datetime(datetime.now(timezone.utc) - timedelta(hours=2))
        response.text = f"""<rss><channel><item><title>FC Mobile player card update</title><link>https://example.com/card-news</link><description>Discussion of cards</description><pubDate>{recent}</pubDate></item></channel></rss>"""
        response.raise_for_status = lambda: None
        client = AsyncMock()
        client.get = AsyncMock(return_value=response)

        result = await secondary_player_search("OVR Messi card", client)
        self.assertIn("Bing News RSS", result)
        self.assertIn("https://example.com/card-news", result)
        self.assertIn("не подтверждённая карточка", result)
        self.assertFalse(is_verified_player_context(result))



if __name__ == "__main__":
    unittest.main()
