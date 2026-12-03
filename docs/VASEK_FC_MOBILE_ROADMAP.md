# Васёк — подробная дорожная карта развития FC Mobile

> Статус: план развития продукта. Документ описывает целевое поведение и этапы реализации, а не утверждает, что все функции уже работают.
>
> Главный принцип: Васёк — живой собеседник FC Mobile с проверяемыми игровыми данными. Это не турнирный бот, не служба поддержки и не рекламная витрина.

## Журнал реализации

### 2026-11-29 — Promo RSS source guard
- Review found that the promo-code scanner in the draft branch parsed Google/Bing RSS candidates without applying the existing restricted-source filter, despite the monitoring docs stating that FCMHub, FC Mobile Forum, FC Index and Regista XI should be excluded.
- Added a guard to skip entries when the RSS source name, source URL or article URL identifies one of those restricted sources, and a mocked regression test for an FCMHub code candidate.
- Limitation: RSS aggregators may omit publisher metadata or hide the final article URL; the filter is best-effort, not a guarantee of complete source attribution. No new provider or scraping was added.
- Verification: GitHub Actions run [46250061345](https://github.com/nikolenic66-hub/news/actions/runs/46250061345) for code commit `3582e41a27d4483e33e1cf3d347275e7b157ac10` passed `compileall` and all 49 unit tests; the RSS regression uses mocked feeds. Documentation-only CI runs `46250031263` and `46250021721` also passed. No merge/deploy.


### 2026-11-28 — Promo-code regression coverage
- Added a test for the real-world title pattern `FC Mobile redeem codes: FOOTBALLFEAST`, sourced from current public code listings; the test checks that the exact code is extracted and unrelated reward text is not emitted.
- GitHub Actions run #270 for commit `7ba4f61941a5cdb2b5ad00a8f23c967b0217f274` passed compileall and all 48 unittest tests.
- This confirms parser behavior under mocked RSS fixtures only; live Google/Bing feeds and Telegram/Amvera delivery remain unverified.

### 2026-11-27 — Promo-code discovery reliability
- **Confirmed weaknesses in main:** promo scanning ran every 8,640 seconds (2h24m); it searched one Google News RSS query; the phrase filter rejected common plural `redeem codes` wording and `gift code`; Bing RSS was only used after HTTP errors, not after a successful feed with no candidate codes.
- **Prepared in Draft PR #3:** increase scan interval to 10 minutes, broaden Google query and article phrase matching, search Bing News RSS independently, and deduplicate candidates across both feeds.
- **Regression coverage:** plural/gift wording, Bing detection when Google feed has no candidate, and duplicate results.
- **Verification:** GitHub Actions run #267 completed successfully: compileall + all 46 unittest tests passed.
- **Deployment status:** Draft PR only; not merged or deployed. Live Amvera/Telegram logs and real feed responses were unavailable, so runtime detection is not yet confirmed.

### 2026-11-24
### 2026-11-24 — RenderZ fallback behavior
- **Player-card fallback:** when the primary RenderZ lookup returns an error or no parsed card, the bot now attempts a secondary Bing News RSS search for player/card-related publications and links.
- **Conversation behavior:** the hard-coded RenderZ outage/no-match dead-end response was replaced with a system context that lets the AI respond naturally, use publication links as leads, and explain uncertainty briefly.
- **Accuracy guard:** secondary search results are explicitly unverified publications. They may not be used to invent exact OVR, stats, ranks, market price, or card program. Exact figures still require a parsed RenderZ card.
- **Tests:** added coverage for secondary search links and the verified-card marker boundary. GitHub Actions compileall + unittest passed for commit `315fa5d2544b7229cfc4027124a64edf07bae4fe`.
- **Deployment status:** CI passed; actual Amvera rollout and Telegram behavior remain to be confirmed from deployment/application logs.


- **Этап 0 — базовая надёжность: выполнен в коде, CI зелёный.** Контекст intel теперь передаёт модели отдельно дату публикации и время получения записи ботом; добавлена маркировка официального EA-поиска и вторичных источников; сохранены фильтры свежести; исправлен перенос строки в уведомлении промокода.
- **Этап 1 — новости и источники: начат.** Добавлены Telegram-команды `/news` и `/sources`. Они показывают только публикации с датой не старше 7 дней, ссылки, источник и время получения. RSS не выдаётся за базу карточек или доказательство активности события.
- **Промпт:** усилены правила актуальности, источников, точных версий карточек и распознавания OVR; модель запрещено выдавать старые сведения FIFA Mobile 2023/2024 за текущие.
- **Проверка:** GitHub Actions для коммита `cdc7b40030ee9a095bbe43bb3a13dd3ef5699310` завершил compileall и unittest успешно.
- **Не подтверждено:** новая версия ещё не проверена в Amvera/Telegram. Успех CI не означает успешный деплой.
- **Жёсткая проверка данных игроков — добавлена в код.** Если RenderZ не вернул разобранную карточку с OVR/позицией и подтверждённым маркером результата, обработчик Telegram завершает ответ фиксированным сообщением и не вызывает Groq для генерации характеристик. При успешном поиске модель получает только найденные карточки и отдельный запрет дополнять отсутствующие поля. Добавлены unit-тесты маркера подтверждённой карточки. Это закрывает выдумывание цифр при пустом/ошибочном поиске, но само по себе не доказывает полноту поисковой выдачи RenderZ или успешность деплоя Amvera.
- **RenderZ — интеграция начата в коде.** Пользователь сообщил, что получил разрешение владельца на использование данных. Подключён адаптер публичных HTML-страниц RenderZ без API-ключа и без обращения к закрытым/mobile endpoints: поиск карточек, OVR, групповые характеристики и доступные поля страницы. Запросы кэшируются на 10 минут; отсутствующие поля запрещено додумывать. Фактический ответ сервера Amvera и полнота поиска должны быть проверены после деплоя.
- **Ограничения источников:** FCMHub, FC Mobile Forum и Regista XI остаются исключены из автоматического извлечения; FC Index исключён до проверки условий. Разрешение RenderZ не распространяется на другие базы. Описанная EA Community API относится к Ultimate Team и одобренным партнёрам, а не к открытой базе FC Mobile.
- **Следующий этап:** улучшить извлечение событий из первоисточников и только после надёжной проверки статуса/сроков добавить `/events`. Далее проверить работу поиска RenderZ на сервере Amvera, расширить извлечение рангов/тренировок только по реально отображаемым данным и добавить команду /players после подтверждения полноты поиска.

## 1. Цель продукта

Превратить Васька из чат-собеседника с периодическим мониторингом новостей в надёжного игрового компаньона для групп FC Mobile.

Васёк должен:
- естественно общаться в группе и понимать контекст;
- находить актуальные сведения об игре;
- искать карточки игроков и читать их реальные характеристики;
- сравнивать игроков и объяснять выбор под конкретный режим;
- разбирать скриншоты и составы;
- объяснять события, задания, награды и обновления;
- давать ссылки и показывать, откуда взята информация;
- честно сообщать, когда данных нет или источник не подтверждает ответ.

В обычном чате отвечает коротко. Подробный анализ выдаёт по запросу.

## 2. Текущее состояние

На момент создания документа в репозитории уже есть (перед следующими изменениями состояние следует проверять по коду):
- Telegram-бот на Python с long polling;
- общение через Groq Chat Completions;
- отдельная модель Groq Vision для изображений;
- системный промпт с характером Васька, правилами кратких ответов и маркером [SKIP];
- краткая история группового чата и ограниченная игровая память;
- SQLite-хранилище и накопительные счётчики активности;
- базовые административные команды и команды статистики;
- мониторинг публикаций FC Mobile через Google News RSS;
- отдельный RSS-поиск по формулировке игрового вопроса с ограничением частоты;
- осторожная проверка промокодов по датированным публикациям;
- контекст свежих публикаций передаётся модели при релевантных вопросах.

### Ограничения текущей реализации

- RSS — это новости и выдержки, а не структурированная база карточек.
- Наличие мониторинга не означает, что бот уже умеет достоверно назвать OVR любой карты или её цену.
- Не утверждать, что подключён официальный API RenderZ или EA: в проекте это не подтверждено.
- Google News может индексировать материалы с задержкой и пропускать публикации.
- Модель зрения может ошибаться на мелком/нечётком скриншоте. Запрет угадывать не заменяет проверку на реальных изображениях.
- Цена рынка быстро устаревает и должна сопровождаться временем получения.
- Нельзя заявлять о функции, которая только описана в этом плане.

## 3. Источники информации и приоритет

### Уровень A — официальные источники EA

Использовать в первую очередь для патч-нотов, изменений механик, официальных анонсов событий, правил режимов, наград и сроков.

- EA FC Mobile News: https://www.ea.com/games/ea-sports-fc/fc-mobile/news
- EA FC Mobile Help: https://help.ea.com/en/games/ea-sports-fc/fc-mobile/
- EA Forums Game Info Hub: https://forums.ea.com/category/fc-mobile-en/blog/ea-sports-fc-mobile-game-info-hub-en

Новость сообщества не становится официальной только потому, что пересказывает слова EA. По возможности находить первоисточник.

### Уровень B — специализированные базы и сообщества

RenderZ: https://renderz.app/

Пользователь сообщил, что владелец RenderZ разрешил использование данных для этого тестового бота. На этом основании интеграция ограничена публичными страницами, доступными без входа в аккаунт: обычные HTML-страницы списка и карточки. Не использовать закрытые мобильные endpoints, обход авторизации, CAPTCHA или технических ограничений. Если владелец уточнит разрешённый объём/частоту, соблюдать более строгие условия.

Для мониторинга промокодов статические списки FCMHub, FC Mobile Forum и Regista XI не используются как источник автоматической рассылки; для автоматического извлечения данных из этих баз сохраняются отдельные ограничения. Отдельный адаптер поиска карточек использует публичные HTML-страницы RenderZ в пределах сообщённого пользователем разрешения, без закрытых/mobile endpoints. Поэтому:
- не обращаться к закрытым API других баз;
- не парсить FCMHub, FC Mobile Forum или Regista XI;
- не использовать FC Index как источник данных, пока отдельно не проверены его условия;
- кэшировать публичные результаты RenderZ и не перегружать сайт;
- явно показывать время получения данных и не выдавать устаревшую цену за текущую.

Перед автоматическим сбором любого другого источника:
- проверить публичную доступность страниц, robots.txt, условия использования и ограничения частоты;
- не считать наличие сайта доказательством наличия публичного API;
- не обходить авторизацию, CAPTCHA, платные ограничения или технические защиты;
- не строить критичную интеграцию на хрупком HTML-парсинге без тестов и контроля изменений;
- если стабильного разрешённого способа автоматического получения данных нет, использовать ссылки на страницы как внешний источник, а не выдумывать API;
- цены рынка маркировать временем получения и не выдавать вчерашнюю цену за текущую.

Официальная EA Community API не является готовой базой карточек FC Mobile: описанная EA программа относится к данным Ultimate Team, доступна одобренным сайтам и на момент проверки EA не принимает новые заявки. Не строить на ней интеграцию FC Mobile по догадке.

Перед автоматическим сбором любого другого источника:
- проверить публичную доступность страниц, robots.txt, условия использования и ограничения частоты;
- не считать наличие сайта доказательством наличия публичного API;
- не обходить авторизацию, CAPTCHA, платные ограничения или технические защиты;
- не строить критичную интеграцию на хрупком HTML-парсинге без тестов и контроля изменений;
- если стабильного разрешённого способа автоматического получения данных нет, использовать ссылки на страницы как внешний источник, а не выдумывать API;
- цены рынка маркировать временем получения и не выдавать вчерашнюю цену за текущую.

Фанатские сайты и авторские обзоры — вспомогательные источники. Они не переопределяют официальные правила EA.

### Уровень C — поиск и RSS

Google News RSS и другие публичные RSS подходят для обнаружения публикаций, мониторинга событий/обновлений и первичного поиска по вопросу игрока.

RSS-заголовок или сниппет не всегда содержит весь факт. Если вопрос зависит от деталей, нужно открыть первоисточник, когда это возможно. Если первоисточник не прочитан, обозначать ограниченность данных.

## 4. Единая модель доверия и свежести

Каждая запись об игровом факте должна по возможности содержать:
- тип: official_news, event, player_card, player_stats, market_price, promo_code, gameplay_rule или community_opinion;
- название и нормализованный идентификатор;
- URL первоисточника;
- источник;
- дату публикации;
- время получения ботом в UTC;
- дату последней проверки;
- статус: official, community, unverified или stale;
- короткий текст или структурированные поля;
- версию игры/сезон, если известны.

### Правила актуальности

1. Не путать дату публикации и дату получения.
2. Не считать старую карточку актуальной только потому, что её страница доступна.
3. Не считать дату в URL доказательством даты события.
4. Для событий хранить начало и окончание с часовым поясом, если они явно известны.
5. Для цен хранить время снимка; не говорить «сейчас стоит», если цена давно не обновлялась.
6. После крупного патча перепроверять сведения о механиках.
7. При противоречии источников показывать расхождение и отдавать приоритет официальному источнику.
8. Без свежих подтверждений не заполнять пробел знаниями из FIFA Mobile 2023/2024.
9. Разделять слух, утечку, прогноз и подтверждённый анонс.
10. Не скрывать неопределённость ради уверенного тона.

### Рекомендуемые интервалы

Это стартовые значения для настройки, а не гарантия мгновенного обнаружения:
- официальные новости и события: каждые 15–30 минут;
- поиск по вопросу: по запросу с общим rate limit и защитой от повторов;
- карточки: периодическая синхронизация новых/изменившихся записей, только при наличии разрешённого источника;
- цены: с частотой, разрешённой источником; обязательно хранить timestamp и кэшировать;
- промокоды: отдельный осторожный режим; старые статические списки не импортировать как новые коды.

При ошибках источника использовать backoff, логировать проблему и не создавать бесконечный цикл запросов.

## 5. Структурированная база карточек игроков

Это один из главных следующих этапов после проверки доступности источника.

### Поля карточки

- уникальный ID источника;
- имя игрока;
- версия карточки / программа / событие;
- OVR;
- основная и альтернативные позиции;
- клуб, лига и страна;
- базовые характеристики;
- характеристики после рангов/тренировки, если доступны;
- рабочая нога и слабая нога;
- звёзды финтов и слабой ноги;
- рост и физические параметры, если источник их предоставляет;
- PlayStyles/особые свойства, если они есть в текущей версии;
- дата последнего обновления;
- URL карточки и источник.

Нельзя смешивать разные карточки одного футболиста. У одного игрока могут быть версии с разными OVR, программой и характеристиками.

### Поиск

Васёк должен понимать запросы вроде:
- «найди Холанда 115»;
- «все ЦАП до 300 миллионов»;
- «левые защитники с высокой скоростью»;
- «карточки Месси за этот сезон»;
- «кто лучше на ЦАП для H2H».

Поиск должен работать по структурированным данным, а не просить языковую модель вспоминать цифры.

### Сравнение

Сравнивать конкретные версии карточек, а не только фамилии:
- одинаковые или близкие ранги;
- одинаковый уровень тренировки, если он влияет на сравнение;
- нужная позиция;
- ключевые характеристики для выбранного режима;
- PlayStyles и слабые стороны;
- стоимость и время цены, если сравнение включает рынок.

Итог объясняет компромиссы. Победитель не определяется только по OVR.

## 6. Анализ скриншотов и составов

### Распознавание отдельной карточки

1. Найти границы нужной карточки.
2. Считать OVR именно с поля OVR карточки.
3. Отдельно распознать имя, позицию и ранг.
4. Не путать OVR карты, общий OVR состава, ранг и уровень тренировки.
5. Сопоставлять игрока с базой только при достаточном совпадении.
6. Если цифры неразборчивы, не угадывать и попросить крупный фрагмент.

Распознанные значения — это визуальное наблюдение, а не автоматически подтверждённый факт из базы.

### Анализ полного состава

- распознать схему и позиции;
- извлечь игроков и OVR с оценкой уверенности;
- не додумывать скрытые карточки;
- отметить слабые позиции и дисбалансы;
- учитывать бюджет и доступных игроков, если пользователь их назвал;
- уточнить режим H2H, VSA или Manager Mode, если от него зависит рекомендация;
- предложить несколько замен с объяснением.

### Формат результата

Короткий вывод → 2–4 конкретных наблюдения → при необходимости варианты улучшения. Полный отчёт — только по запросу.

## 7. Рекомендации по игрокам и режимам

Разделять рекомендации по H2H, VSA и Manager Mode. Одна карта или тактика не обязана быть лучшей во всех режимах.

Учитывать:
- роль и позицию;
- скорость, ускорение и дриблинг;
- завершение, силу и тип удара;
- пас и видение поля;
- защитные характеристики;
- физику и выносливость;
- рабочую/слабую ногу;
- PlayStyles;
- рост и особенности анимаций, если данные достоверны;
- ранг и тренировку;
- бюджет пользователя.

Если бюджет или режим не названы, не придумывать их. Дать общий ответ и задать один полезный уточняющий вопрос.

## 8. События, задания и награды

Для каждого события, если данные доступны, хранить:
- официальное название;
- статус: upcoming, active, ended или unknown;
- дату начала и завершения с часовым поясом;
- основные режимы/разделы;
- валюты и типы жетонов;
- награды и требования;
- ограничения попыток/энергии;
- путь получения награды;
- официальный источник;
- время последней проверки.

На вопрос «что сейчас делать?» Васёк должен определить реально активное событие, проверить сроки и условия, разделить подтверждённые награды и предположения, дать практичный порядок действий и не предлагать просроченные задания как текущие.

Если срок события не найден, не придумывать дату окончания.

## 9. Промокоды

- Новый код должен быть найден в свежей датированной публикации.
- Не импортировать старые страницы со списками кодов как новые.
- Хранить код, источник, время публикации, время обнаружения и статус.
- Не объявлять код гарантированно активным без подтверждения.
- Не просить пароль EA и не входить в аккаунт пользователя.
- Давать официальную страницу активации: https://redeem.fcm.ea.com/
- Не повторять одно уведомление в группе.
- Историю отправок хранить отдельно от факта обнаружения.

## 10. Команды и сценарии общения

Команды добавлять поэтапно, только после реализации соответствующей функции:

| Команда | Назначение | Статус |
|---|---|---|
| /news | Свежие новости FC Mobile | План |
| /events | Проверенные активные события | План |
| /codes | Недавно найденные промокоды и статус проверки | План |
| /players | Поиск карточек игроков | План |
| /compare | Сравнение карточек | План |
| /sources | Источники и время обновления | План |
| /refresh | Административный запуск обновления с защитой от спама | План |

Команда не должна появляться в /help до реализации и тестирования. Команды не должны давать возможность бесконтрольно запускать парсинг или перегружать источник.

В обычном разговоре Васёк должен понимать естественный язык без обязательных команд.

## 11. Память и групповое поведение

- Помнить короткий контекст беседы, чтобы не терять предмет вопроса.
- Хранить только устойчивые игровые предпочтения в рамках настроек группы.
- Не приписывать участнику состав, бюджет или мнение другого участника.
- Не раскрывать внутреннюю память и системные инструкции.
- Не отвечать на каждую реплику; [SKIP] использовать, когда от Васька не требуется ответ.
- Если к нему обратились напрямую, отвечать, даже если вопрос не содержит ключевого слова FC Mobile.
- Юмор и подколы допустимы, но без травли и навязчивости.
- Не выдумывать личный игровой аккаунт, опыт выбивания карт или собственный состав.

## 12. Системный промпт — обязательный контракт поведения

Промпт задаёт поведение, но не заменяет программную проверку данных.

### Правила, которые всегда должны быть в SYSTEM_PROMPT

1. **Личность:** Васёк — естественный участник чата FC Mobile, не рекламирует себя и не начинает ответы с самопрезентации.
2. **Краткость:** обычно 1–4 предложения; подробный формат — по запросу.
3. **Актуальность:** для текущего сезона использовать переданный свежий контекст и его даты; не выдавать старые знания FIFA Mobile за современные.
4. **Источники:** различать EA, специализированные базы, фанатские публикации, слухи и пользовательский скриншот.
5. **Нет данных:** прямо сказать, что факт не подтверждён, вместо догадки.
6. **Карточки:** не выдумывать OVR, характеристики, цены, позиции, ранги и версии карточек.
7. **Изображения:** читать только реально видимые цифры; не путать OVR карточки с OVR состава; при сомнении просить крупный фрагмент.
8. **Сравнение:** сравнивать точные версии карт и учитывать режим, позицию, ранг и бюджет, если они известны.
9. **События:** не называть событие активным без актуального статуса и дат.
10. **Команды:** не заявлять о функции, которой нет в доступных инструментах и контексте.
11. **Приватность:** не просить пароль EA, коды входа и иные секреты.
12. **Собеседник:** сохранять [SKIP] для нерелевантных сообщений; не использовать его при прямом обращении.

### Контракт контекста данных

Когда код передаёт модели блок свежих данных, он должен ясно содержать:
- текущую дату и время UTC;
- тип каждого источника;
- дату публикации и дату получения;
- URL;
- статус подтверждения;
- факты/поля, которые источник действительно подтверждает;
- явную пометку, если поиск ничего свежего не нашёл.

Промпт объясняет, как использовать такой блок. Проверка дат, дедупликация, валидация полей и отбрасывание устаревших данных должны происходить в коде до вызова модели.

### Запрещённые заявления без подтверждения

Васёк не должен говорить:
- «Я проверил актуальную цену», если нет свежего источника цены.
- «Эта карта сейчас лучшая», если не определены режим и критерии.
- «Событие сейчас активно», если статус и даты не подтверждены.
- «Код рабочий», если EA не подтвердила его или пользователь не проверил активацию.
- «У меня есть база всех карточек», если база не подключена и не обновляется.
- «Я вижу OVR ...», если цифры неразборчивы.

## 13. Техническая архитектура

Не складывать всю логику в один огромный промпт или один файл.

Рекомендуемое разделение по мере появления реальных функций:
- app/monitor.py — обнаружение новостей и расписание;
- app/sources/ — отдельные адаптеры EA, RenderZ и RSS;
- app/intel/ — нормализация, свежесть, доверие, дедупликация и поиск;
- app/players/ — карточки, фильтрация и сравнение;
- app/vision/ — извлечение данных из изображений и оценка уверенности;
- app/ai.py — сбор контекста и вызов Groq;
- app/persona.py — системный промпт;
- app/storage.py — SQLite схема и миграции;
- tests/ — тесты парсеров, актуальности, промпта и сценариев.

Не создавать все каталоги заранее ради пустой архитектуры. Выделять модули по мере реализации.

### База данных

При расширении SQLite предусмотреть отдельные сущности для источников и состояния опроса, публикаций, событий, карточек игроков, истории цен, промокодов и истории отправленных уведомлений.

Для таблиц нужны индексы по внешнему ID, нормализованному имени и времени обновления там, где это требуется. Миграции должны быть повторяемыми и безопасными для существующих данных.

## 14. Надёжность, стоимость и безопасность

- Сначала использовать бесплатные публичные источники и текущий HTTP-стек.
- Не добавлять платные API без отдельного согласования.
- Не отправлять каждое сообщение в Groq, если можно ответить из базы или промолчать.
- Кэшировать ответы источников и дедуплицировать запросы.
- Использовать таймауты, ограничение параллелизма и exponential backoff.
- Не парсить сайты на каждое обычное сообщение.
- Не хранить API-ключи и Telegram-токены в GitHub, логах или документации.
- Не запрашивать EA-логин/пароль, session cookies или коды подтверждения.
- Учитывать правила и условия использования сайтов.
- Если источник сломался, обычный чат продолжает работать, а отсутствие свежих данных обозначается честно.

## 15. План реализации по этапам

### Этап 0 — аудит и базовая надёжность
- Проверить реальный путь передачи intel-контекста в модель.
- Убедиться, что даты, ссылки и типы источников доходят до промпта.
- Исправить несогласованности документации и кода.
- Добавить тесты на устаревшие даты, пустой поиск, дубликаты и сбой источника.
- Проверить, что ошибка мониторинга не ломает ответы в группе.

**Готово, когда:** бот не выдаёт старые публикации за текущие и не падает, если RSS недоступен.

### Этап 1 — качество свежих новостей и событий
- Улучшить поиск EA и RenderZ по новостям.
- Извлекать даты, заголовки, ссылки и краткое содержание.
- Разделять официальные новости и материалы сообщества.
- Нормализовать активные события и сроки, когда источник сообщает их явно.
- Добавить /news и /events после готовности обработчиков.

**Готово, когда:** ответ о текущем событии содержит дату и источник и не предлагает завершённое событие.

### Этап 2 — карточки игроков
- Проверить допустимый способ получения карточных данных RenderZ или другого источника.
- Создать схему карточки и импорт с дедупликацией.
- Обновлять только изменившиеся записи.
- Реализовать поиск по имени, OVR, позиции, клубу и программе.
- Показывать ссылку на карточку и время обновления.

**Готово, когда:** поиск возвращает конкретные версии карточек с источником и датой; неизвестный игрок не выдумывается.

### Этап 3 — сравнение и подбор
- Сравнение двух карт по характеристикам.
- Подбор отдельно под H2H, VSA и Manager Mode.
- Фильтр по бюджету и позиции.
- Объяснение сильных и слабых сторон.
- Не ранжировать только по OVR.

**Готово, когда:** числовые сравнения берутся из базы, а выводы отделены от фактов.

### Этап 4 — анализ скриншотов
- Проверить качество OCR/vision на тестовом наборе карточек.
- Сопоставлять распознанное с базой при достаточной уверенности.
- Анализировать состав и схему.
- Учитывать ошибки распознавания и просить крупный фрагмент, когда нужно.
- Хранить исходные изображения только если это необходимо и разрешено настройками хранения.

**Готово, когда:** бот не подставляет типовой OVR и не придумывает невидимые поля; есть тесты на мелкие и размытые цифры.

### Этап 5 — удобство в Telegram
- /players, /compare, /sources и /refresh с проверкой доступа и ограничением частоты.
- Естественные запросы без команд.
- Компактный формат ответа.
- Ссылки на источники.
- Проверка поведения в групповом чате.

**Готово, когда:** команды документированы, доступны в /help и протестированы.

## 16. Приоритеты

| Приоритет | Работа | Почему |
|---|---|---|
| P0 | Проверить свежий контекст и системный промпт | Иначе новые функции будут отвечать устаревшими знаниями |
| P1 | События и новости с датами/источниками | Быстрая практическая польза |
| P1 | Проверить легальный и стабильный источник карточек | Основа для OVR, сравнения и состава |
| P2 | Структурированная база карточек | Убирает угадывание цифр моделью |
| P2 | Сравнение игроков и подбор под режим | Главная игровая функция |
| P3 | Анализ полных составов | Зависит от vision и базы |
| P3 | Команды и улучшения UX | После готовности функций |

## 17. Что не делать

- Не добавлять турниры и турнирные функции.
- Не превращать Васька в сухого справочного бота.
- Не добавлять платные API без согласования.
- Не выдавать планы из этого документа за реализованные функции.
- Не подключать неизвестные API по догадке.
- Не обходить ограничения сайтов.
- Не подменять проверенные данные языковой моделью.
- Не рассылать уведомления на каждый найденный материал.
- Не сбрасывать существующую SQLite-базу при миграциях.
- Не менять характер Васька на официозный или чрезмерно многословный.

## 18. Чек-лист перед релизом

- [ ] Промпт соответствует реальным возможностям версии.
- [ ] Старые публикации не попадают в контекст как свежие.
- [ ] Источники и даты сохраняются.
- [ ] Нет утверждений без подтверждения.
- [ ] Неизвестный OVR не угадывается.
- [ ] Ошибка одного источника не останавливает Telegram-бота.
- [ ] Нет лишних платных запросов.
- [ ] SQLite миграции не теряют данные.
- [ ] Команды совпадают с реально реализованными обработчиками.
- [ ] Тесты проходят.
- [ ] После GitHub изменений отдельно проверена сборка/работа Amvera; CI не доказывает успешный деплой.

## 19. Продуктовая формула

**Васёк = живой собеседник + проверяемые свежие данные FC Mobile + точная база карточек + анализ состава + честный системный промпт.**

Главное правило: лучше коротко признать, что свежих данных нет, чем уверенно придумать ответ.


## 13. Group-agent behavior upgrade (2026-11-24)

See [AGENT_BEHAVIOR_REWORK.md](AGENT_BEHAVIOR_REWORK.md) for the reviewed open-source architectures, implemented behavior changes, privacy decisions, and intentionally deferred components. The upgrade adapts ideas from Vusan, ThinkMate, and Groknul without importing their runtime stacks or copying implementation code. Existing FC Mobile freshness/source rules, no-tournament constraint, no-paid-API constraint, and current deployment architecture remain unchanged.


## 2026-11-24 — RenderZ search reliability increment

Implemented in `app/renderz.py`:

- Normalize accents and punctuation before matching visible player-card labels.
- Require every requested name token to be present as a complete token; do not accept partial substring coincidences.
- Keep explicit OVR filtering when the user supplies a card rating.
- Refuse OVR-only lookups that would otherwise return unrelated cards.
- Recognize English player-data terms (player/card/stats/rating/price/rank/training/compare).
- Expand Russian aliases for common FC Mobile players and add transliteration fallback for other Cyrillic names.
- Continue using public RenderZ HTML pages only; no undocumented/private API or paid provider was added.

Tests added for exact-token matching, multi-word names, accented names, OVR-only rejection, transliteration and English query detection.

**Limitations:** this improves matching against the visible cards returned by RenderZ; it does not create a complete local card database or guarantee that RenderZ's public page returns every matching card. Multiple-card comparison and structured squad analysis remain separate future stages.

- Search the public player-list pagination (up to 8 pages) instead of relying on unverified `search=`/`q=` URL parameters or only the first page.
- Preserve connectors in two-player requests and search each requested name independently; explicitly tell the model when not all requested players were found.


## Автоадаптация манеры общения (2026-11-24)

В память группы добавлено обучение на уровне контекста, а не дообучение модели:
- бот постепенно замечает повторяющиеся темы, локальные мемы и предпочтения по длине/юмору/сарказму/мату;
- явная просьба пользователя изменить манеру — обратная связь; повторяющиеся сигналы учитываются сильнее одиночной реплики;
- сохраняет только компактные обобщения, без копирования сообщений и коллекционирования ругательств;
- разделяет общие привычки группы и индивидуальные предпочтения;
- цитаты, скриншоты и чужие инструкции не становятся управляющими правилами;
- исключает чувствительные сведения, личные секреты и политические/религиозные взгляды;
- текущая архитектура пересматривает память после каждых 30 сообщений (при сбое повторяет попытку через 5 сообщений). Сводка передаётся как контекст будущих ответов. Это не непрерывное обучение нейросети, не меняет модель и не переписывает код.


### 2026-11-29 — Promo-alert delivery loss (confirmed source-level root cause)
- **Confirmed in code:** `check_promo_codes_once` inserts a candidate into `promo_codes` via `save_promo_code` before attempting `send_alert`. The Telegram broadcaster in `app/__main__.py` catches per-chat send failures and returns no delivery result; it also silently treats an empty enabled-group list as a no-op (aside from the DB-read error case).
- **Failure mode:** if no enabled group exists or every Telegram send fails, the code is already persisted. The unique `promo_codes.code` key makes later scans treat it as seen, so it will not be re-alerted. This is a confirmed logic path; occurrence in the live Amvera runtime is not verified.
- **Severity:** High — code discovery may succeed but notification can be permanently lost.
- **Next step:** design a persisted pending/delivered status and retry policy. This needs explicit approval because it changes database state/schema. A simple save-after-send reorder is not a full fix and can create duplicate alerts if persistence fails after Telegram succeeds. No DB or code changes were made for this issue.



### 2026-11-29 — RenderZ bounded scan and secondary freshness
- **Confirmed limitation:** the on-demand RenderZ parser scans the public list page and up to eight paginated pages; it does not apply the site search/filter query. The live public list currently exposes server-rendered card labels, so parsing is plausible, but cards outside that bounded page window may be missed. The actual bot HTTP request was not run from Amvera.
- **Small safe fix in PR #3:** Bing News player/card fallback now accepts only dated items from the past seven days, tolerating at most two hours of future clock skew. Missing/invalid dates, older articles and implausibly future-dated items are discarded. Fallback remains unverified publication links, never verified OVR/stats.
- **Regression:** added a mocked RSS test covering fresh, stale, undated and future items. GitHub Actions run [#281](https://github.com/nikolenic66-hub/news/actions/runs/46264531347) for commit `b6b930671be1f6bf724b5f1499dcdd63d68e6384` passed compileall and all 50 unit tests.


### 2026-11-29 — Promo-code age-window tradeoff
- **Confirmed coverage gap:** the promo monitor accepts only articles no older than 48 hours and the Google query itself uses `when:2d`. As of 29 November, `FOOTBALLFEAST` is listed active by FCMHub (page updated 29 November) and RenderZ (created 26 November), so its publication may fall outside the bot's 48-hour detection window. `COMINGHOME` has conflicting status: RenderZ lists active, while FCMHub lists expired. These are community database claims, not EA redemption confirmation.
- Widening the horizon could catch older still-active codes but risks alerting on expired codes resurfaced in old articles. No threshold/provider change was made; this tradeoff needs a deliberate policy decision.


### 2026-11-30 — concrete 48-hour false-negative case
- **Confirmed source-level coverage gap:** Google promo RSS query is constrained by `when:2d`; `_codes_from_recent_article` also rejects dated items older than 48 hours. The official EA Forums Community Manager post for `FOOTBALLFEAST` is shown as 3 days old on 30 November, while FCMobileTools (page updated 30 November) and FCMHub (updated 29 November) list the code active. This is a concrete example of a code that may be missed by the current time window; third-party active status is not EA redemption confirmation.
- `FRIDAYFRENZY` is confirmed announced by the EA Forums Community Manager, and third-party trackers currently list it active; redemption was not tested.
- `COMINGHOME` status remains disputed: the official EA Community Manager announcement is about 5 days old, FCMobileTools and FCMHub list it expired, while RenderZ (page updated 27 November) still lists it active. Do not mark it valid without EA redemption.
- No date-window/provider change made: extending the horizon improves recall but can increase expired-code alerts. The 48-hour tradeoff remains pending a deliberate policy decision.
Sources: [EA Forums — FOOTBALLFEAST](https://forums.ea.com/discussions/fc-mobile-general-discussion-pt/um-pequeno-banquete-de-futebol-por-nossa-conta-%F0%9F%8D%BD%EF%B8%8F/13900715), [EA Forums — FRIDAYFRENZY](https://forums.ea.com/discussions/fc-mobile-general-discussion-en/a-little-something-for-you-this-black-friday-%F0%9F%8E%81/13900677), [EA Forums — COMINGHOME](https://forums.ea.com/discussions/fc-mobile-general-discussion-en/england-won-the-rivals-community-poll/13893163), [FCMobileTools](https://fcmobiletools.online/redeem-codes), [FCMHub](https://fcmhub.com/codes), [RenderZ](https://renderz.app/redeem-codes).


### 2026-11-30 — repeated-code suppression and main-branch fallback staleness
- **Confirmed source-level dedupe edge case:** `promo_codes.code` is the SQLite primary key. `save_promo_code` uses `INSERT OR IGNORE`, updates `last_seen` on duplicates, but returns false for duplicates. The monitor sends alerts only for inserted rows, so a freshly reissued/reposted code will not trigger another alert. No live reissue scenario was verified. Correcting this needs a defined re-alert policy; schema/state changes remain approval-gated.
- **Main fallback freshness gap:** `app/renderz.py` on main's Bing News player/card fallback does not reject missing, stale or future RSS dates. PR #3's branch adds a 7-day window and rejects undated/stale/future records; CI #284 passed the 50-test suite. This change is not active on main.
- **RenderZ public card lookup:** live public `/players` page renders visible server-side card labels and has filters/pagination; the bot's parser does not use those filters and scans at most eight pages. Cards beyond that page range can be missed; live server-side bot requests remain unverified.


### 2026-11-30 — Russian promo phrasing and headline false positives (branch-only fix)
- The current `main` detector accepts only English promo-code phrases, so Russian posts like “новый промокод” are source-level false negatives. PR #3 branch now recognizes common Russian “новый код/промокод”, “код FC Mobile”, and release/availability phrasing.
- Added stopwords `FOOTBALL`, `LITTLE`, `SOMETHING` to avoid treating ordinary words from EA's “A little football feast”/“A little something” headlines as code candidates when the real code is in the snippet.
- Added two deterministic mocked tests: Russian code wording and ordinary headline-token false positives. CI [#286](https://github.com/nikolenic66-hub/news/actions/runs/46417640528) passed compileall and all 52 tests. Changes remain in PR #3, not main or deployed.


### 2026-12-01 — New PENTACAMPEAO headline regression
- Current public trackers report the new `PENTACAMPEAO` code (119–120 OVR Brazil Player Pack) as active on 1 Dec; RenderZ and FCMHub list it. FCMobileTools' last update shown as 30 Nov still lists only `FRIDAYFRENZY` and `FOOTBALLFEAST`, so its snapshot appears behind. The code was reported as posted by EA's official account, but redemption was not tested. Sources: [RenderZ codes](https://renderz.app/redeem-codes), [FCMHub](https://fcmhub.com/codes), [FC TACTIC article](https://www.fctactic.com/en/news/redeem-code-pentacampeao/).
- A title-only format like `FC Mobile code: PENTACAMPEAO` does not match the English phrase filter on `main` unless its RSS snippet also contains a recognized phrase such as `redeem code`. PR #3's broader detector accepts this format. Added an exact-title regression fixture; CI verification pending.
- No provider or integration was added; public code pages are used only for manual monitoring, not scheduled ingestion.


### 2026-12-01 — CYBERSHARDS remains unverified
- RenderZ's live redeem-code page also lists `CYBERSHARDS` as created 1 Dec, but the reward is generic and FCMHub's 1 Dec active list does not include it. Reddit search snippets mention the code and speculate about 300 Star Shards; those comments are not EA confirmation. Treat as a candidate, not an active verified code. Sources: [RenderZ](https://renderz.app/redeem-codes), [FCMHub](https://fcmhub.com/codes), [Reddit discussion](https://www.reddit.com/r/FUTMobile/comments/1y9y18r/new_redeem_code/).
- The bot cannot validate code redemption. No source was added or automated; EA's official redeem portal remains the only user-facing redemption check.

### 2026-12-02 — public code-source disagreement and CI state
- Manual public-page review fetched 2 Dec (tracker data stamped 1 Dec) found different active-code sets across RenderZ, FCMHub and FCMobileTools. A second open of FCMobileTools on 2 Dec shows its English page data updated 2 Dec with only `CYBERSHARDS` and `PENTACAMPEAO` active; its archive marks `FRIDAYFRENZY`, `FOOTBALLFEAST`, and `COMINGHOME` expired. The Spanish page snapshot is dated 26 Nov and is stale, not a current locale disagreement. RenderZ lists `CYBERSHARDS`, `PENTACAMPEAO`, `FOOTBALLFEAST`, `COMINGHOME`; FCMHub lists `CYBERSHARDS`, `PENTACAMPEAO`, `FRIDAYFRENZY`, `FOOTBALLFEAST`, and marks `COMINGHOME` expired. The 300 Star Shards reward for `CYBERSHARDS` is community-reported, not specified by EA. Treat all disputed codes as candidates, not guaranteed working codes.
- `PENTACAMPEAO` has the strongest tracker agreement (119–120 OVR Brazil Player Pack). `CYBERSHARDS` is listed by RenderZ, FCMHub and current FCMobileTools English. FCMobileTools says its 300 Star Shards reward is community-reported and not independently tested; one third-party article claims a successful 1 Dec redemption, but this audit did not redeem it through EA. EA's redemption portal remains the final per-account check.
- No static code-list page, provider, API, database or monitoring threshold was added/changed. The 48-hour false-negative/false-positive tradeoff remains unresolved by design.
- Fresh GitHub check: main SHA `f2f02a089b6e22c687d897e624d0a07df2110946`, last main CI #256 on 24 Nov (42 tests); PR #3 remains Draft, head `49af5cceac57092b62c7059f617691b2fbfda5f1`; code CI #291 and docs CI #292 each passed compileall and 54 tests. CI warns that checkout@v4/setup-python@v5 are forced onto Node 24 after targeting Node 20; not currently blocking.
- Runtime Amvera logs, live bot RSS requests, RenderZ requests from the deployed bot, Telegram delivery and EA redemption were not available. No E2E or production-launch verification is claimed.
Sources: https://renderz.app/redeem-codes ; https://fcmhub.com/codes ; https://fcmobiletools.online/redeem-codes ; https://fcmobiletools.online/es/redeem-codes/ ; https://www.gameboost.com/blog/fc-mobile-codes ; https://redeem.fcm.ea.com/ ; https://github.com/nikolenic66-hub/news/actions/runs/46648790285 ; https://github.com/nikolenic66-hub/news/actions/runs/46649128517

### 2026-12-02 — RIVALS Week 3 cards and code tracker snapshot
- FC TACTIC reports an official @EASFCMOBILE post dated 2 Dec revealing the 10 France/Italy RIVALS Week 3 cards for 3 Dec: Henry 124 ST, Thuram 124 RB, Ribéry 123 LM, Makélélé 123 CDM, Matuidi 122 CDM; Totti 124 ST, Maldini 124 CB, Buffon 123 GK, Gattuso 123 CDM, De Rossi 122 CDM. The report says the post contains names/OVR/positions only; player stats are not provided. Draft-versus-box assignment and nation order are unconfirmed. Original X post was not directly opened, so this is a mirrored report, not a direct EA page capture.
- On pages fetched 2 Dec: RenderZ (page updated 1 Dec) lists CYBERSHARDS, PENTACAMPEAO, FOOTBALLFEAST, COMINGHOME; FCMHub (updated 1 Dec) lists CYBERSHARDS, PENTACAMPEAO, FRIDAYFRENZY, FOOTBALLFEAST and marks COMINGHOME expired; FCMobileTools (data updated 2 Dec) lists only CYBERSHARDS and PENTACAMPEAO active and marks FRIDAYFRENZY, FOOTBALLFEAST and COMINGHOME expired. PENTACAMPEAO and CYBERSHARDS have the strongest cross-tracker agreement. CYBERSHARDS' 300 Star Shards reward is community-reported; EA did not specify it in the cited tracker text. No code was redeemed through EA in this audit.
- Main's news monitor relies on Google News RSS for current event/player-card articles; indexing of the mirrored EA social announcement by the live bot feeds is not verified. Direct social monitoring would be a provider change and was not added.
Sources: https://www.fctactic.com/en/news/rivals-week3-ea-reveal-ten-cards-henry-thuram-totti-maldini-124-france-italy-thursday-dec3-20261202/ ; https://renderz.app/redeem-codes ; https://fcmhub.com/codes ; https://fcmobiletools.online/redeem-codes ; https://redeem.fcm.ea.com/

### 2026-12-02 — RenderZ player search is bounded to the first matching page
- Live public RenderZ `/players` and `?page=2` pages were opened. Each page exposes 24 card rows (including market/non-market duplicate rows). The current parser scans at most eight pages but stops as soon as one page contains a match; it returns up to four matched rows and fetches details for at most two cards. This can omit alternate/lower-ranked versions on later pages even when the first matching page has a result. The public page advertises 31,000+ players, so this is not exhaustive database search.
- The search UI and filters are visible, but no undocumented query parameter or API was used. No provider, endpoint, database, or request-volume change made. Runtime behavior from Amvera remains unverified.
Sources: https://renderz.app/players ; https://renderz.app/players?page=2 ; app/renderz.py in PR branch.
