# Vasek AI reliability and intelligence upgrade

Date: 2026-12-12

## Scope of this increment

This branch is the first implementation pass against the existing Vasek roadmap. It deliberately keeps the current Python, Telegram Bot API, Groq and SQLite stack. No paid provider, new external API account, tournament feature, secret, credential or Amvera runtime setting is introduced.

## Changes implemented

### Better model context and answer capacity

- Raised the normal answer ceiling from 360 to 700 tokens.
- Raised the vision answer ceiling from 650 to 900 tokens.
- Increased the auxiliary system-context budget from 2,200 to 6,000 characters.
- Increased the retained model conversation window from 5 to 10 messages.
- Increased per-message text caps while retaining bounded prompts and the existing semaphore / rate-limit retry behavior.

These are request-size improvements, not a model upgrade or fine-tuning. Actual quality remains dependent on the configured Groq model, its provider limits, and the quality/freshness of retrieved data.

### Promo-code discovery and delivery

- Promo scans now run every 10 minutes instead of every 2 hours 24 minutes.
- Added a second, independent Bing News RSS search alongside Google News RSS.
- Broadened detection to recognize English and Russian code-announcement wording.
- Added support for hyphenated 4x4 redeem-code formats.
- Added ISO-8601 RSS date parsing.
- Added per-cycle deduplication and restricted-publisher filtering.
- Added a SQLite outbox: code discovery and the alert text are persisted together; each enabled group has an individual delivery record; successful deliveries are marked; failed deliveries remain pending and are retried on later scans.
- If no enabled group exists when a code is found, the alert remains pending rather than being silently lost.

A code found in an article remains an unverified candidate. The bot does not redeem codes or claim EA validity.

### Player-search freshness

- Secondary Bing News player/card search now rejects undated, older-than-seven-day, and implausibly future-dated results.
- These links remain secondary leads only and never become verified card statistics.
- Verified RenderZ query contexts are cached in SQLite across restarts with the existing 10-minute positive / 45-second negative TTLs. Only bounded parsed context is stored, not raw HTML.
- Parsed player cards are also stored as structured SQLite records: card URL (version identity), player name, OVR, position, visible grouped stats, detail fields, source URL and fetch time. Later exact-name / exact-OVR lookups can reuse those records within the 10-minute freshness window. The cache grows only from cards actually searched; it is not an exhaustive game database.

## Data migration and compatibility

The new promo_alerts and promo_alert_deliveries tables are created with CREATE TABLE IF NOT EXISTS during normal startup. Existing promo_codes, messages, group memory and user activity are not dropped or rewritten. Existing code records are not retroactively announced; only newly discovered codes create outbox entries.

## Validation

GitHub Actions runs:
- Python compileall over app
- python -m unittest discover -s tests -v

The PR must pass CI before this branch is considered code-validated. CI does not verify live Groq quality, Telegram group permissions, persistent-volume behavior on Amvera, or production delivery. Those require a post-deploy smoke test.

## Remaining work — not claimed as implemented

This increment does not yet deliver the full Vasek 2.0 roadmap. The following still require separate implementation and tests:

1. Expand the on-demand structured cache into broader coverage, with field-level freshness, safe refresh policy and reconciliation when RenderZ changes a card page. The current cache contains only cards already encountered in user searches.
2. Reliable multi-player comparison and H2H/VSA/Manager Mode recommendations based only on verified fields.
3. Multi-stage squad screenshot extraction with OCR/vision confidence and database cross-checking.
4. A bounded agent/tool loop for query planning and source verification. Current data retrieval is still deterministic code before the model call, not autonomous tool use.
5. More extensive scenario tests against anonymized real FC Mobile screenshots and representative group conversations.
6. Amvera deployment smoke test and confirmation that SQLite lives on persistent storage.

No claim is made that this branch has been deployed to Amvera or that the production bot is already using these changes.
