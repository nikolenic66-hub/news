import os
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

os.environ.setdefault('DB_PATH', ':memory:')

from app import monitor
from app.monitor import extract_active_codes, parse_rss, _codes_from_recent_article


class MonitorParsingTests(unittest.IsolatedAsyncioTestCase):
    def test_extracts_only_active_codes(self):
        page = """
        <h2>Active Codes</h2>
        <div>COMINGHOME - England player pack</div>
        <div>CHOOSEYOURSIDE - Draft voucher</div>
        <h2>Expired Codes</h2>
        <div>AUTUMNCRUNCH</div>
        """
        self.assertEqual(
            extract_active_codes(page),
            ["COMINGHOME", "CHOOSEYOURSIDE"],
        )

    def test_does_not_guess_without_active_section(self):
        self.assertEqual(
            extract_active_codes("<p>New code: COMINGHOME</p>"),
            [],
        )

    def test_promo_code_article_must_be_recent(self):
        recent = format_datetime(datetime.now(timezone.utc) - timedelta(hours=3))
        stale = format_datetime(datetime.now(timezone.utc) - timedelta(days=30))
        base = {
            "title": "New FC Mobile redeem code: WINTER2026",
            "summary": "Redeem code WINTER2026 for rewards",
        }
        self.assertEqual(
            _codes_from_recent_article({**base, "published": recent}),
            ["WINTER2026"],
        )
        self.assertEqual(
            _codes_from_recent_article({**base, "published": stale}),
            [],
        )

    def test_promo_article_accepts_iso8601_publication_dates(self):
        recent = datetime.now(timezone.utc) - timedelta(minutes=5)
        iso_dates = (
            recent.isoformat().replace("+00:00", "Z"),
            recent.replace(tzinfo=None).isoformat(),
        )
        for published in iso_dates:
            with self.subTest(published=published):
                self.assertEqual(
                    _codes_from_recent_article({
                        "title": "FC Mobile redeem code: ISO2026",
                        "summary": "Redeem code ISO2026 for rewards",
                        "published": published,
                    }),
                    ["ISO2026"],
                )

    def test_promo_code_requires_explicit_new_code_language(self):
        recent = format_datetime(datetime.now(timezone.utc) - timedelta(hours=1))
        self.assertEqual(
            _codes_from_recent_article({
                "title": "FC Mobile gameplay update WINTER2026",
                "summary": "A new season is coming",
                "published": recent,
            }),
            [],
        )

    def test_promo_scan_interval_is_ten_minutes(self):
        self.assertEqual(monitor.PROMO_CHECK_SECONDS, 600)

    def test_promo_article_accepts_plural_redeem_codes_and_gift_code(self):
        recent = format_datetime(datetime.now(timezone.utc) - timedelta(minutes=5))
        self.assertEqual(
            _codes_from_recent_article({
                "title": "FC Mobile Redeem Codes - November 27",
                "summary": "New gift code: FRIDAYFRENZY for rewards",
                "published": recent,
            }),
            ["FRIDAYFRENZY"],
        )

    def test_promo_article_extracts_footballfeast_from_current_headline_format(self):
        recent = format_datetime(datetime.now(timezone.utc) - timedelta(minutes=5))
        self.assertEqual(
            _codes_from_recent_article({
                "title": "FC Mobile redeem codes: FOOTBALLFEAST",
                "summary": "Use FOOTBALLFEAST for a Draft Voucher and Rank Up Points",
                "published": recent,
            }),
            ["FOOTBALLFEAST"],
        )

    def test_promo_article_recognizes_russian_new_code_phrase(self):
        recent = format_datetime(datetime.now(timezone.utc) - timedelta(minutes=5))
        self.assertEqual(
            _codes_from_recent_article({
                "title": "Новый промокод FC Mobile: WINTER2026",
                "summary": "Вышел новый промокод WINTER2026 для наград",
                "published": recent,
            }),
            ["WINTER2026"],
        )

    def test_promo_article_ignores_common_headline_words(self):
        recent = format_datetime(datetime.now(timezone.utc) - timedelta(minutes=5))
        self.assertEqual(
            _codes_from_recent_article({
                "title": "A little football feast, on us!",
                "summary": "Redeem code FOOTBALLFEAST to claim a pack in FC Mobile",
                "published": recent,
            }),
            ["FOOTBALLFEAST"],
        )

    def test_promo_article_accepts_fc_mobile_code_title_and_ignores_pack_words(self):
        recent = format_datetime(datetime.now(timezone.utc) - timedelta(minutes=5))
        self.assertEqual(
            _codes_from_recent_article({
                "title": "FC Mobile code: FRIDAYFRENZY — free 118-120 OVR Rivals Pack",
                "summary": "Black Friday giveaway",
                "published": recent,
            }),
            ["FRIDAYFRENZY"],
        )

    def test_promo_article_accepts_pentacampeao_headline_without_redeem_phrase(self):
        recent = format_datetime(datetime.now(timezone.utc) - timedelta(minutes=5))
        self.assertEqual(
            _codes_from_recent_article({
                "title": "FC Mobile code: PENTACAMPEAO — free 119-120 OVR Brazil Player Pack",
                "summary": "Brazil wins Rivals Week 2 poll",
                "published": recent,
            }),
            ["PENTACAMPEAO"],
        )

    def test_promo_article_extracts_cybershards_from_actual_ea_social_format(self):
        recent = format_datetime(datetime.now(timezone.utc) - timedelta(minutes=5))
        self.assertEqual(
            _codes_from_recent_article({
                "title": "Something extra to power up your squad",
                "summary": 'Redeem code "CYBERSHARDS" to claim your reward in FC Mobile',
                "published": recent,
            }),
            ["CYBERSHARDS"],
        )

    async def test_promo_scan_finds_code_from_bing_when_google_feed_is_empty(self):
        from unittest.mock import AsyncMock, patch

        recent = format_datetime(datetime.now(timezone.utc) - timedelta(minutes=5))
        empty_feed = "<rss><channel/></rss>"
        bing_feed = f"""<rss><channel><item>
            <title>FC Mobile Redeem Codes - November 27</title>
            <link>https://example.com/new-code</link>
            <description>New gift code: FRIDAYFRENZY for rewards</description>
            <pubDate>{recent}</pubDate>
            <source url="https://example.com">Example</source>
        </item></channel></rss>"""

        alert = AsyncMock()
        with patch.object(monitor, "_get_text", new=AsyncMock(side_effect=[empty_feed, bing_feed])) as fetch:
            with patch.object(monitor, "save_promo_code", new=AsyncMock(return_value=True)) as save:
                count = await monitor.check_promo_codes_once(object(), alert)

        self.assertEqual(count, 1)
        self.assertEqual(fetch.await_count, 2)
        self.assertEqual(save.await_count, 1)
        self.assertIn("FRIDAYFRENZY", alert.await_args.args[0])
        self.assertIn("Bing News promo-code search", alert.await_args.args[0])

    async def test_promo_scan_skips_restricted_publisher_sources(self):
        from unittest.mock import AsyncMock, patch

        recent = format_datetime(datetime.now(timezone.utc) - timedelta(minutes=5))
        restricted_feed = f"""<rss><channel><item>
            <title>FC Mobile redeem codes: RESTRICTEDCODE</title>
            <link>https://fcmhub.com/codes</link>
            <description>New redeem code: RESTRICTEDCODE</description>
            <pubDate>{recent}</pubDate>
            <source url="https://fcmhub.com/codes">FCMHub</source>
        </item></channel></rss>"""

        alert = AsyncMock()
        with patch.object(monitor, "_get_text", new=AsyncMock(return_value=restricted_feed)) as fetch:
            with patch.object(monitor, "save_promo_code", new=AsyncMock(return_value=True)) as save:
                count = await monitor.check_promo_codes_once(object(), alert)

        self.assertEqual(count, 0)
        self.assertEqual(fetch.await_count, 2)
        save.assert_not_awaited()
        alert.assert_not_awaited()

    async def test_promo_scan_deduplicates_codes_found_in_both_feeds(self):
        from unittest.mock import AsyncMock, patch

        recent = format_datetime(datetime.now(timezone.utc) - timedelta(minutes=5))
        feed = f"""<rss><channel><item>
            <title>FC Mobile Redeem Codes - November 27</title>
            <link>https://example.com/new-code</link>
            <description>New gift code: FRIDAYFRENZY for rewards</description>
            <pubDate>{recent}</pubDate>
            <source url="https://example.com">Example</source>
        </item></channel></rss>"""

        alert = AsyncMock()
        with patch.object(monitor, "_get_text", new=AsyncMock(return_value=feed)) as fetch:
            with patch.object(monitor, "save_promo_code", new=AsyncMock(return_value=True)) as save:
                count = await monitor.check_promo_codes_once(object(), alert)

        self.assertEqual(count, 1)
        self.assertEqual(fetch.await_count, 2)
        self.assertEqual(save.await_count, 1)
        self.assertEqual(alert.await_count, 1)

    def test_rss_parser_reads_basic_items(self):
        feed = """<?xml version="1.0"?>
        <rss><channel><item>
          <title>FC Mobile update</title>
          <link>https://example.com/news</link>
          <description>New gameplay update</description>
          <pubDate>Tue, 24 Nov 2026 10:00:00 GMT</pubDate>
          <source url="https://example.com">Example</source>
        </item></channel></rss>"""
        entries = parse_rss(feed)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["title"], "FC Mobile update")
        self.assertEqual(entries[0]["source"], "Example")
        self.assertEqual(entries[0]["source_url"], "https://example.com")

    def test_renderz_is_allowed_and_other_restricted_sources_stay_blocked(self):
        self.assertFalse(monitor._is_disallowed_source({
            "source": "RenderZ", "source_url": "https://renderz.app/news"
        }))
        self.assertFalse(monitor._is_disallowed_source({
            "source": "Google News", "url": "https://renderz.app/player/123"
        }))
        self.assertTrue(monitor._is_disallowed_source({
            "source": "FCMHub", "source_url": "https://fcmhub.com/players"
        }))
        self.assertTrue(monitor._is_disallowed_source({
            "source": "FC Mobile Forum", "source_url": "https://www.fcmobileforum.com/players"
        }))
        self.assertTrue(monitor._is_disallowed_source({
            "source": "FC Index", "source_url": "https://fcindex.app/players"
        }))
        self.assertTrue(monitor._is_disallowed_source({
            "source": "Regista XI", "source_url": "https://registaxi.abdulwasaylodhi.com/players"
        }))
        self.assertFalse(monitor._is_disallowed_source({
            "source": "EA Sports", "source_url": "https://www.ea.com/news"
        }))


    async def test_question_context_refreshes_live_and_ignores_old_articles(self):
        from unittest.mock import AsyncMock, patch

        fresh_date = format_datetime(datetime.now(timezone.utc) - timedelta(hours=2))
        stale_date = format_datetime(datetime.now(timezone.utc) - timedelta(days=90))
        fresh = ("events_updates", "FC Mobile Rivals event guide", "New event rewards", "https://example.com/fresh", "Example", fresh_date, "2026-11-24 17:00:00")
        stale = ("official_news", "Old FIFA Mobile 2024 update", "Old data", "https://example.com/old", "Example", stale_date, "2026-08-26 10:00:00")

        with patch.object(monitor.time, "monotonic", return_value=10000), \
             patch.object(monitor, "_last_question_refresh", 0), \
             patch.object(monitor, "_get_text", new=AsyncMock(return_value="<rss><channel></channel></rss>")) as fetch, \
             patch.object(monitor, "save_intel_item", new=AsyncMock()), \
             patch.object(monitor, "get_recent_intel", new=AsyncMock(return_value=[fresh, stale])), \
             patch.object(monitor, "get_recent_promo_codes", new=AsyncMock(return_value=[])):
            context = await monitor.build_intel_context("Что сейчас за событие?", object())

        fetch.assert_awaited_once()
        self.assertIn("FC Mobile Rivals event guide", context)
        self.assertNotIn("Old FIFA Mobile 2024 update", context)
        self.assertIn("АКТУАЛЬНОСТЬ", context)
        self.assertIn("получено ботом: 2026-11-24 17:00:00 UTC", context)
        self.assertIn("сообщество/вторичный источник", context)
        self.assertIn("when%3A14d", fetch.await_args.args[1])

    async def test_empty_live_context_explicitly_rejects_old_knowledge(self):
        from unittest.mock import AsyncMock, patch

        with patch.object(monitor, "_last_question_refresh", 10**12), \
             patch.object(monitor, "get_recent_intel", new=AsyncMock(return_value=[])), \
             patch.object(monitor, "get_recent_promo_codes", new=AsyncMock(return_value=[])):
            context = await monitor.build_intel_context("Какие сейчас новые карты FC Mobile?")

        self.assertIn("СВЕЖИХ ПУБЛИКАЦИЙ НЕ НАЙДЕНО", context)
        self.assertIn("свежий факт сейчас подтвердить не удалось", context)

if __name__ == "__main__":
    unittest.main()


class IntelDigestTests(unittest.TestCase):
    def test_news_digest_keeps_only_fresh_dated_records(self):
        now = datetime(2026, 11, 24, 17, 0, tzinfo=timezone.utc)
        fresh = ("events_updates", "Текущий ивент", "Награды", "https://example.com/new", "Example", format_datetime(now - timedelta(hours=2)), "2026-11-24 16:00:00")
        old = ("events_updates", "Старый ивент", "Устарело", "https://example.com/old", "Example", format_datetime(now - timedelta(days=30)), "2026-10-25 16:00:00")
        missing_date = ("events_updates", "Без даты", "", "https://example.com/none", "Example", "", "2026-11-24 16:00:00")
        digest = monitor.format_news_digest([fresh, old, missing_date], now=now)
        self.assertIn("Текущий ивент", digest)
        self.assertNotIn("Старый ивент", digest)
        self.assertNotIn("Без даты", digest)
        self.assertIn("https://example.com/new", digest)

    def test_sources_digest_shows_source_and_fetch_time(self):
        item = ("official_news", "EA update", "", "https://example.com/ea", "EA Sports", "Tue, 24 Nov 2026 16:00:00 GMT", "2026-11-24 16:10:00")
        digest = monitor.format_sources_status([item])
        self.assertIn("EA Sports", digest)
        self.assertIn("официальный поиск", digest)
        self.assertIn("2026-11-24 16:10:00", digest)
