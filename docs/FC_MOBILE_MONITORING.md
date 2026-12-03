# Васёк — мониторинг FC Mobile и быстрые промокоды

## Что делает модуль
- Ищет промокоды в датированных публикациях за последние 48 часов каждые 10 минут (Google News RSS + независимый Bing News RSS поиск).
- Проверяет расширенные Google News RSS запросы по официальным EA новостям, событиям, наградам, карточкам и мете каждые 15 минут.
- При вопросе игрока о текущем событии/обновлении/карте дополнительно запускает поиск Google News по формулировке вопроса (не чаще одного раза в 90 секунд на процесс).
- Сохраняет публикации и замеченные коды в SQLite, не рассылая один и тот же код повторно.
- Рассылает возможный код только если он найден в свежей публикации с явной формулировкой (new/redeem/promo/gift code, code released/available) и ещё не встречался в базе. В одном цикле Google и Bing результаты дедуплицируются.
- Промокодный монитор пропускает записи, если RSS явно указывает FCMHub, FC Mobile Forum, FC Index или Regista XI в имени источника, source URL либо ссылке статьи. Если агрегатор скрывает издателя, этот фильтр не может гарантировать распознавание; полнота метаданных RSS остаётся ограничением.
- Передаёт Groq только публикации с проверяемой датой за последние 7 дней, добавляя текущую дату UTC, дату получения каждой записи ботом, тип/уровень источника и ссылку. Это помогает отличать дату публикации от момента фактического получения данных и не выдавать знания FIFA Mobile 2023/2024 за актуальные.

## Источники
- EA FC Mobile News: https://www.ea.com/games/ea-sports-fc/fc-mobile/news
- EA redeem FAQ: https://www.ea.com/en-gb/playtesting/news/redeem-code-faq
- Google News RSS queries for EA news, codes, gameplay and meta, plus Bing News RSS for promo-code search. Only dated RSS titles/snippets are processed. RenderZ, FCMHub, FC Mobile Forum and Regista XI database content are excluded from scheduled promo-code ingestion; FC Index remains excluded until its terms are reviewed.

## Важные ограничения
- EA redemption portal не предоставляет публичной проверки валидности кода. Поэтому найденный в RSS код считается возможным и не подтверждённым EA, пока игрок не проверит его на официальной странице.
- Сборщик не вводит код в аккаунт пользователя и не просит EA логин/пароль.
- Google News и Bing News могут индексировать публикации с задержкой или пропускать их. Мониторинг использует только датированные заголовки и краткие RSS-выдержки, не открывает полные статьи и не гарантирует мгновенное обнаружение каждого кода. Два поисковых канала повышают шанс обнаружения, но не гарантируют полноту.
- Статические страницы со списками активных кодов не используются для рассылки: на них могут оставаться старые коды без даты публикации. Старые статьи старше 48 часов и публикации с датой более чем на 2 часа в будущем игнорируются.
- RSS даёт заголовки и краткие выдержки, а не полноценную базу карточек/цен рынка. Для мониторинга промокодов RenderZ, FCMHub, FC Mobile Forum и Regista XI не используются как статические списки кодов; FCMHub, FC Mobile Forum и Regista XI также исключены из автоматического извлечения данных из-за ограничений их условий. Отдельно: поиск карточек игроков в этом проекте использует только публичные HTML-страницы RenderZ в рамках сообщённого пользователем разрешения; закрытые/mobile endpoints не используются. FC Index исключён до отдельной проверки условий. Для точных OVR, характеристик и цен нужен другой разрешённый источник или письменная лицензия. Официальная EA Community API описана для Ultimate Team и одобренных партнёров, а не как открытая база FC Mobile.
- Васёк распознаёт фото и изображения-документы через Groq Vision; в группе для гарантированного анализа нужно ответить на изображение или упомянуть бота в подписи.

## Интервалы и стоимость
- Опрос выполняется внутри текущего процесса Amvera, без отдельного сервера и новой БД.
- Промокоды проверяются по Google News и Bing News RSS каждые 10 минут; учитываются только датированные публикации за последние 48 часов. Остальные RSS-новости — раз в 15 минут. Поиск по конкретному вопросу ограничен одним запросом в 90 секунд. Используются HTTP GET запросы, без платных API.
- Для постоянной истории SQLite должна находиться на подключённом persistent storage.


## Known delivery reliability issue (confirmed by source review, runtime not verified)
The promo-code monitor currently persists a newly found code before broadcasting it. Telegram send failures are caught and logged by the broadcaster, which does not return a success/failure status. If no enabled group is found or all deliveries fail, the saved code is deduplicated on later scans and the alert is not retried. Fixing this robustly requires a persisted delivery state/retry policy and separate approval for database changes; simply swapping send/save order can cause duplicate alerts if persistence fails after a successful send.


## Coverage tradeoff: 48-hour promo-code window
The 48-hour age filter (and Google query `when:2d`) intentionally excludes older articles. That can miss codes that remain active beyond two days: on 29 November, FCMHub (updated that day) and RenderZ (updated 27 November) still list `FOOTBALLFEAST`, dated 26 November. `COMINGHOME` status conflicts across these pages (RenderZ says active; FCMHub says expired). This is only community-list evidence, not EA validation. A longer horizon may improve recall but also increase expired-code false positives; no provider or window change is approved in this audit.
Sources: https://fcmhub.com/codes and https://renderz.app/redeem-codes


### Проверка статуса на 30 ноября 2026
- `FOOTBALLFEAST` опубликован официальным EA Community Manager 3 дня назад, но FCMobileTools (обновлено 30 ноября) и FCMHub (29 ноября) всё ещё перечисляют его активным. Поэтому ограничение `when:2d` + 48 часов может пропустить код, который сторонние списки продолжают считать активным. EA announcement подтверждает выпуск, не redemption.
- `FRIDAYFRENZY` — официальный EA Community Manager announcement; FCMobileTools указывает active на 30 ноября.
- `COMINGHOME` спорный: RenderZ ещё отображает active (страница датирована 27 ноября), FCMMobileTools/FCMHub — expired; EA пост старше 48 часов. Не считать подтверждённо действующим.
- Порог не расширялся: требуется баланс recall/expired false positives.
Sources: https://forums.ea.com/discussions/fc-mobile-general-discussion-pt/um-pequeno-banquete-de-futebol-por-nossa-conta-%F0%9F%8D%BD%EF%B8%8F/13900715 ; https://forums.ea.com/discussions/fc-mobile-general-discussion-en/a-little-something-for-you-this-black-friday-%F0%9F%8E%81/13900677 ; https://forums.ea.com/discussions/fc-mobile-general-discussion-en/england-won-the-rivals-community-poll/13893163 ; https://fcmobiletools.online/redeem-codes ; https://fcmhub.com/codes ; https://renderz.app/redeem-codes


### Additional source-level gaps found on 30 November
- Duplicate/reissued code: `promo_codes.code` is unique; duplicate `save_promo_code` calls update `last_seen` but return false, and alerts are only sent on insert. A code reposted/reissued therefore cannot produce a fresh alert under current dedupe policy. No DB policy/schema change made.
- In main, RenderZ's Bing RSS fallback includes the top five items without date filtering. PR #3 adds a 7-day published-date filter (rejects undated, older, or future results); CI #284 is green, but this is branch-only.
- Public RenderZ `/players` HTML was opened today and shows visible server-rendered cards plus filter/pagination controls. The bot still scans only the first eight pages and does not apply the site filters.


### Promo phrase detection update (30 Nov, PR branch only)
The main detector is English-phrase-only. PR #3 adds common Russian promo-code phrases and excludes ordinary title words `FOOTBALL`, `LITTLE`, and `SOMETHING` from code candidates. Two mocked regression tests cover Russian wording and headline false positives. CI #286 passed 52 tests: https://github.com/nikolenic66-hub/news/actions/runs/46417640528. Not merged or deployed.`;


### EA social-only code announcements — 1 December 2026
- The scheduled promo-code scan uses Google News RSS and Bing News RSS. There is no direct monitor for EA's social accounts; these aggregators may surface social posts but this is not guaranteed.
- Today, `CYBERSHARDS` was found in a mirrored feed of the official `@EASFCMOBILE` post. The post itself was not directly accessible on X in this audit, the live RSS feeds could not be fetched here, and EA redemption was not tested. FCMHub's page updated 1 December lists `PENTACAMPEAO`, `FRIDAYFRENZY`, and `FOOTBALLFEAST` but omits `CYBERSHARDS`; this discrepancy is tracker coverage, not proof of validity.
- A mocked parser regression now checks the actual social-post phrasing (`Something extra to power up your squad — Redeem code CYBERSHARDS`). CI #291 passed 54 tests. This verifies extraction logic only, not whether live RSS returns the post.
- Direct social monitoring would be a source/provider change and remains pending separate approval.
Sources: https://fcmhub.com/codes ; mirrored EA social feed: https://www.sotwe.com/firsthalfyt?lang=en and https://www.sotwe.com/srkanekar05

### Daily source snapshot — 2 December 2026 (manual web review)
- The pages fetched on 2 Dec show source data last updated 1 Dec and do not agree on the active-code set. RenderZ lists `CYBERSHARDS`, `PENTACAMPEAO`, `FOOTBALLFEAST`, and `COMINGHOME`; FCMHub lists `CYBERSHARDS`, `PENTACAMPEAO`, `FRIDAYFRENZY`, and `FOOTBALLFEAST`, while marking `COMINGHOME` expired. FCMobileTools' current English page was rechecked on 2 Dec; its visible data stamp says updated 1 Dec: it lists only `CYBERSHARDS` and `PENTACAMPEAO` as active, and marks `FRIDAYFRENZY`, `FOOTBALLFEAST`, and `COMINGHOME` expired in its archive. Its Spanish page snapshot says data updated 26 Nov and is stale, so it must not be compared as a current locale variant. This is a source/localization consistency gap, not proof of EA redemption status.
- `PENTACAMPEAO` is the strongest-consensus current candidate: RenderZ, FCMHub and current FCMobileTools English list it with a 119–120 OVR Brazil Player Pack. `CYBERSHARDS` appears on all three current English tracker pages; FCMobileTools labels the 300 Star Shards reward community-reported and says it was not independently tested. A third-party article claims both codes were redeemed on 1 Dec, but this audit did not verify redemption through EA.
- `FRIDAYFRENZY` is listed by FCMHub, but RenderZ's current active-code excerpt omits it and current FCMobileTools English marks it expired. `FOOTBALLFEAST` is listed by RenderZ/FCMHub but current FCMobileTools English marks it expired; another 1 Dec tracker article also reports it expired/invalid. `COMINGHOME` remains disputed (RenderZ active vs FCMHub and current FCMobileTools English expired). Do not present any of these conflicting statuses as guaranteed.
- No code was redeemed through an EA account. The official EA redemption portal remains the final per-account check. No static code-list page was added to scheduled ingestion, no provider was changed, and the 48-hour detection window was not widened.
- Main remains at `f2f02a089b6e22c687d897e624d0a07df2110946` (24 Nov); latest main CI #256 passed 42 tests on 24 Nov. PR #3 branch head `49af5cceac57092b62c7059f617691b2fbfda5f1`; code CI #291 and docs CI #292 passed compileall and 54 tests. The CI logs warn that checkout@v4/setup-python@v5 target Node 20 and are being forced to Node 24; builds currently pass.
- Amvera runtime, deployed RenderZ requests, live Google/Bing RSS from the bot and Telegram delivery remain unavailable for this audit. Manual public-page review is not an end-to-end bot check.
Sources: https://renderz.app/redeem-codes ; https://fcmhub.com/codes ; https://fcmobiletools.online/redeem-codes ; https://fcmobiletools.online/es/redeem-codes/ ; https://www.gameboost.com/blog/fc-mobile-codes ; https://redeem.fcm.ea.com/ ; CI #291 https://github.com/nikolenic66-hub/news/actions/runs/46648790285 ; CI #292 https://github.com/nikolenic66-hub/news/actions/runs/46649128517 ; main CI #256 https://github.com/nikolenic66-hub/news/actions/runs/45456621915

### FC Mobile event snapshot — 2 December 2026
- FC TACTIC reports a 2 Dec @EASFCMOBILE post revealing the 10 RIVALS Week 3 cards for France vs Italy, arriving 3 Dec: France — Henry 124 ST, Thuram 124 RB, Ribéry 123 LM, Makélélé 123 CDM, Matuidi 122 CDM; Italy — Totti 124 ST, Maldini 124 CB, Buffon 123 GK, Gattuso 123 CDM, De Rossi 122 CDM. The article says the post shows names, OVR and positions only; stats are not yet provided. The split between draft and boxes and which nation opens first are explicitly unconfirmed. This is a report of an official social post via a third-party mirror; the original X post was not opened directly in this audit.
- The current main news feeds use Google News RSS for event/player-card coverage, but whether Google/Bing RSS has indexed this specific post is unverified. No direct social provider or player-card data source was added.
Source: https://www.fctactic.com/en/news/rivals-week3-ea-reveal-ten-cards-henry-thuram-totti-maldini-124-france-italy-thursday-dec3-20261202/

### RenderZ player-list bounds — live page check 2 December 2026
- Opened the public `/players` page and its `?page=2` link. Each rendered page exposes 24 card rows in the HTML text; some are duplicate market/non-market entries for the same card. The branch's `player_context` scans at most eight pages, stops at the first page with any matching cards, returns at most four matches, and fetches detail pages for only the first two. Thus it is not a full 31,000-player search: cards on later pages or additional versions beyond the first matching page may be omitted. This is a confirmed bounded-search limitation, not a RenderZ outage.
- The UI exposes search and many filters, but the bot deliberately does not submit undocumented search/filter parameters. No endpoint, provider or request-volume change was made.
Sources: https://renderz.app/players ; https://renderz.app/players?page=2 ; code: https://github.com/nikolenic66-hub/news/blob/fix/promo-code-detection-20261127/app/renderz.py

### 2026-12-02 — RSS date-format compatibility and EA code evidence
- **Potential parser false negative:** main's `_parse_date` only calls `email.utils.parsedate_to_datetime`. An ISO-8601 publication timestamp is rejected as invalid, after which `_codes_from_recent_article` silently skips the item. No live Google/Bing item with this format was observed in this audit, so this is a compatibility gap, not a confirmed production miss.
- **PR #3 change:** date parsing now falls back to `datetime.fromisoformat` (including a trailing `Z`; timezone-naive values are interpreted as UTC). A regression test covers both ISO-8601 forms. This does not change sources, the 48-hour horizon, database schema or alert policy.
- **EA announcement evidence:** EA Forums Community Manager `EA_Pulsar` published `PENTACAMPEAO` (119–120 OVR Brazil Player Pack) and `CYBERSHARDS` announcements on 1 Dec. EA's code FAQ says codes may be distributed through livestreams, social channels, in-game messages or email. These are EA release announcements, not proof that redemption still succeeds for every account.
- **Independent third-party test claims:** Elektrik GG says it tested `CYBERSHARDS` and `PENTACAMPEAO` on 2 Dec, and `FRIDAYFRENZY` on 30 Nov; it marks `FOOTBALLFEAST` and `COMINGHOME` expired on 30 Nov. This is the site's own testing, not an EA redemption confirmation performed by this project.
- **Tracker disagreement remains:** RenderZ and FCMHub still show some older codes as active while Elektrik GG and FCMobileTools' English page show a narrower active set. Prefer `CYBERSHARDS` and `PENTACAMPEAO` as the strongest current candidates; label `FRIDAYFRENZY` disputed and do not claim `FOOTBALLFEAST` or `COMINGHOME` as definitely active.
- No EA account was used, no code was redeemed by this project, and no new provider/source was integrated.
Sources: https://forums.ea.com/discussions/fc-mobile-general-discussion-en/brazil-takes-the-crown-in-our-rivals-week-2-poll-%F0%9F%87%A7%F0%9F%87%B7%F0%9F%91%91/13907296 ; https://forums.ea.com/discussions/fc-mobile-general-discussion-en/something-extra-to-power-up-your-squad-%E2%9A%A1/13907285 ; https://forums.ea.com/blog/ea-sports-fc-mobile-game-info-hub-en/info-ea-sports-fc%E2%84%A2---mobile-redeem-code-faq/8036725 ; https://sjkelectrical.com.my/fc-mobile/redeem-codes/ ; https://renderz.app/redeem-codes ; https://fcmhub.com/codes ; https://fcmobiletools.online/redeem-codes
