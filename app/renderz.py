"""Read player-card data from RenderZ's public, unauthenticated web pages.

This deliberately uses ordinary page URLs and server-rendered HTML. It does not
call undocumented/private endpoints, impersonate the mobile app, or bypass access
controls. Keep requests low-volume and cache results.
"""
from __future__ import annotations

import asyncio
import aiosqlite
import email.utils
import json
import logging
import re
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import quote_plus, urljoin

from .config import DB_PATH
import xml.etree.ElementTree as ET

BASE_URL = "https://renderz.app"
PLAYERS_URL = BASE_URL + "/players"
CACHE_TTL = 600
NEGATIVE_CACHE_TTL = 45
log = logging.getLogger(__name__)
REQUEST_TIMEOUT = 18
MAX_RESULTS = 4
MAX_SEARCH_PAGES = 8


_cache: dict[str, tuple[float, str]] = {}
_cache_lock = asyncio.Lock()


async def _load_persistent_cache(cache_key: str):
    """Load a query result from SQLite while respecting positive/negative TTLs."""
    try:
        async with aiosqlite.connect(DB_PATH, timeout=10) as db:
            row = await (await db.execute(
                "SELECT context, fetched_at FROM player_card_search_cache WHERE cache_key=?",
                (cache_key,),
            )).fetchone()
    except Exception as exc:
        log.debug("Player cache read unavailable: %s", type(exc).__name__)
        return None
    if not row:
        return None
    context, fetched_at = row
    ttl = CACHE_TTL if is_verified_player_context(context) else NEGATIVE_CACHE_TTL
    age = time.time() - float(fetched_at)
    if age < 0 or age >= ttl:
        return None
    return context


async def _load_cached_cards(player_query: str):
    """Return fresh, previously parsed cards matching every requested name token."""
    requested_ovr_match = re.search(r"\b(\d{2,3})\b", player_query or "")
    requested_ovr = int(requested_ovr_match.group(1)) if requested_ovr_match else None
    aliases = {
        "месси":"messi","дейк":"dijk","дэйк":"dijk","роналду":"ronaldo","роналдо":"ronaldo","холанд":"haaland",
        "мбаппе":"mbappe","беллингем":"bellingham","винисиус":"vinicius","салах":"salah",
        "кейн":"kane","ямал":"yamal","родри":"rodri","сон":"son","фоден":"foden",
        "неймар":"neymar","эссьен":"essien","руни":"rooney","фердинанд":"ferdinand",
        "зидан":"zidane","кака":"kaka","рибери":"ribery",
    }
    normalized_query = " ".join(aliases.get(token.casefold(), _transliterate_name_token(token)) for token in (player_query or "").split())
    query_tokens = [token for token in _search_tokens(normalized_query) if not token.isdigit()]
    if not query_tokens:
        return []
    try:
        async with aiosqlite.connect(DB_PATH, timeout=10) as db:
            rows = await (await db.execute(
                "SELECT card_json,detail_json,fetched_at FROM player_cards WHERE fetched_at>=? ORDER BY fetched_at DESC LIMIT 500",
                (time.time() - CACHE_TTL,),
            )).fetchall()
    except Exception as exc:
        log.debug("Structured player cache read unavailable: %s", type(exc).__name__)
        return []
    matches = []
    now = time.time()
    for card_json, detail_json, fetched_at in rows:
        if now - float(fetched_at) < 0:
            continue
        try:
            card = json.loads(card_json)
            detail = json.loads(detail_json)
        except (TypeError, ValueError):
            continue
        if requested_ovr is not None and int(card.get("ovr", 0)) != requested_ovr:
            continue
        name = detail.get("name") or " ".join((card.get("label") or "").split()[2:])
        if all(token in _search_tokens(name) for token in query_tokens):
            matches.append({"card": card, "detail": detail, "fetched_at": float(fetched_at)})
    matches.sort(key=lambda item: item["fetched_at"], reverse=True)
    return matches[:MAX_RESULTS]


async def _save_player_card(card: dict, detail: dict):
    """Persist only parsed public card fields and their source URL, never raw page HTML."""
    label_parts = (card.get("label") or "").split()
    fallback_name = " ".join(label_parts[2:]) if len(label_parts) > 2 else " ".join(label_parts)
    player_name = (detail.get("name") or fallback_name)[:120]
    try:
        async with aiosqlite.connect(DB_PATH, timeout=10) as db:
            await db.execute("DELETE FROM player_cards WHERE fetched_at<?", (time.time() - 30 * 24 * 3600,))
            await db.execute(
                "INSERT INTO player_cards(card_url,player_name,ovr,position,card_json,detail_json,fetched_at) "
                "VALUES(?,?,?,?,?,?,?) ON CONFLICT(card_url) DO UPDATE SET "
                "player_name=excluded.player_name,ovr=excluded.ovr,position=excluded.position,"
                "card_json=excluded.card_json,detail_json=excluded.detail_json,fetched_at=excluded.fetched_at",
                (
                    card["url"], player_name, int(card.get("ovr", 0)), card.get("position", ""),
                    json.dumps(card, ensure_ascii=False), json.dumps(detail or {}, ensure_ascii=False), time.time(),
                ),
            )
            await db.commit()
    except Exception as exc:
        # The card cache is an optimization; a failed write must not block a live answer.
        log.debug("Structured player cache write unavailable: %s", type(exc).__name__)


async def _save_persistent_cache(cache_key: str, context: str):
    """Persist only bounded, source-grounded query context; never store raw pages."""
    try:
        async with aiosqlite.connect(DB_PATH, timeout=10) as db:
            await db.execute("DELETE FROM player_card_search_cache WHERE fetched_at<?", (time.time() - 7 * 24 * 3600,))
            await db.execute(
                "INSERT INTO player_card_search_cache(cache_key,context,fetched_at) VALUES(?,?,?) "
                "ON CONFLICT(cache_key) DO UPDATE SET context=excluded.context,fetched_at=excluded.fetched_at",
                (cache_key, (context or "")[:9000], time.time()),
            )
            await db.commit()
    except Exception as exc:
        # A cache write must never make a live player lookup fail.
        log.debug("Player cache write unavailable: %s", type(exc).__name__)


class _PageText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text: list[str] = []
        self.links: list[tuple[str, str]] = []
        self._anchor_depth = 0
        self._anchor_href = ""
        self._anchor_text: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            attrs = dict(attrs)
            self._anchor_depth += 1
            if self._anchor_depth == 1:
                self._anchor_href = attrs.get("href", "")
                self._anchor_text = []

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._anchor_depth:
            self._anchor_depth -= 1
            if self._anchor_depth == 0:
                label = " ".join(" ".join(self._anchor_text).split())
                if self._anchor_href and label:
                    self.links.append((self._anchor_href, label))
                self._anchor_href = ""
                self._anchor_text = []

    def handle_data(self, data):
        value = " ".join((data or "").split())
        if not value:
            return
        self.text.append(value)
        if self._anchor_depth:
            self._anchor_text.append(value)


def _parse_html(source: str) -> _PageText:
    parser = _PageText()
    parser.feed(source or "")
    parser.close()
    return parser


def _normalise_search_text(value: str) -> str:
    """Normalise accents, punctuation and case before comparing player names."""
    import unicodedata

    value = unicodedata.normalize("NFKD", value or "")
    value = "".join(char for char in value if not unicodedata.combining(char))
    return value.casefold().replace("’", "'").replace(chr(96), "'")


def _search_tokens(value: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", _normalise_search_text(value))


_CYRILLIC_TO_LATIN = str.maketrans({
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e",
    "ё": "e", "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k",
    "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
    "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts",
    "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "", "ы": "y", "ь": "",
    "э": "e", "ю": "yu", "я": "ya",
})


def _transliterate_name_token(token: str) -> str:
    """Fallback transliteration for Russian player names not in the alias list."""
    return token.casefold().translate(_CYRILLIC_TO_LATIN) if re.search(r"[а-яё]", token, re.I) else token


def _player_links(source: str, query: str) -> list[dict]:
    parser = _parse_html(source)
    requested_ovr_match = re.search(r"\b(\d{2,3})\b", query)
    requested_ovr = int(requested_ovr_match.group(1)) if requested_ovr_match else None
    query_tokens = [token for token in _search_tokens(query) if not token.isdigit()]
    # Require the complete player name, not a coincidental substring match.
    if not query_tokens:
        return []

    found = []
    seen = set()
    for href, label in parser.links:
        if not re.match(r"^/player/[A-Za-z0-9_-]+", href):
            continue
        full = urljoin(BASE_URL, href)
        label_tokens = _search_tokens(label)
        if not all(token in label_tokens for token in query_tokens):
            continue
        if full in seen:
            existing = next((item for item in found if item["url"] == full), None)
            duplicate_price = re.search(r"\b(\d+(?:\.\d+)?\s*[KMB])\b", label, re.I)
            if existing and duplicate_price and "market_price" not in existing:
                existing["market_price"] = duplicate_price.group(1).replace(" ", "")
            continue
        # Parse only values visibly present in RenderZ's public HTML.
        match = re.search(r"\b(\d{2,3})\s+(GK|CB|LB|RB|LWB|RWB|CDM|CM|CAM|LM|RM|LW|RW|CF|ST)\b", label, re.I)
        if not match:
            continue
        if requested_ovr is not None and int(match.group(1)) != requested_ovr:
            continue
        item = {
            "url": full,
            "label": label,
            "ovr": int(match.group(1)),
            "position": match.group(2).upper(),
        }
        market_price = re.search(r"\b(\d+(?:\.\d+)?\s*[KMB])\b", label, re.I)
        if market_price:
            item["market_price"] = market_price.group(1).replace(" ", "")
        for key, pattern in {
            "PAC": r"(\d{1,3})\s+PAC",
            "SHO": r"(\d{1,3})\s+SHO",
            "PAS": r"(\d{1,3})\s+PAS",
            "DRI": r"(\d{1,3})\s+DRI",
            "DEF": r"(\d{1,3})\s+DEF",
            "PHY": r"(\d{1,3})\s+PHY",
        }.items():
            value = re.search(pattern, label, re.I)
            if value:
                item[key] = int(value.group(1))
        seen.add(full)
        found.append(item)
    return found[:MAX_RESULTS]

def _detail_fields(source: str) -> dict:
    parser = _parse_html(source)
    text = " ".join(parser.text)
    result = {}
    heading = re.search(r"([^|]{2,90}?)\s*[—-]\s*(\d{2,3})\s*OVR", text, re.I)
    if heading:
        result["name"] = heading.group(1).strip()
        result["ovr"] = int(heading.group(2))
    for label, pattern in {
        "nation": r"NATION/REGION\s+([A-Za-zÀ-ÿ .'-]+?)(?=\s+(?:Skill Moves|STRONG FOOT|Height|Weight|Work Rate|Added on))",
        "height": r"Height\s+([^|]{1,30}?)(?=\s+Weight)",
        "weight": r"Weight\s+(\d{1,3}\s*kg)",
        "work_rate": r"Work Rate \(ATT\) / Work Rate \(DEF\)\s+([A-Za-z]+/[A-Za-z]+)",
        "added_on": r"Added on\s+(\d{1,2}/\d{1,2}/\d{4})",
    }.items():
        match = re.search(pattern, text, re.I)
        if match:
            result[label] = match.group(1).strip()
    program = re.search(r"Dislike\s+([A-Za-zÀ-ÿ0-9 '&-]{2,50}?)\s+Player", text)
    if program:
        result["program"] = program.group(1).strip()
    skill_moves = re.search(r"Skill Moves\s+\((\d)\)", text)
    if skill_moves:
        result["skill_moves"] = skill_moves.group(1)
    strong_foot = re.search(r"STRONG FOOT / WEAK FOOT\s+(RIGHT|LEFT)\s+/\s+\((\d)\)", text)
    if strong_foot:
        result["strong_foot"] = strong_foot.group(1) + " / weak " + strong_foot.group(2)
    playstyle_names = (
        "Relentless", "Anticipate", "First Touch", "Power Header", "Long Throw",
        "Trivela", "Finesse Shot", "Flair", "Aerial", "Quick Step", "Technical",
        "Press Proven", "Intercept", "Jockey", "Block", "Bruiser", "Tiki Taka",
        "Pinged Pass", "Whipped Pass", "Incisive Pass", "Long Ball Pass", "Dead Ball",
        "Chip Shot", "Power Shot", "Acrobatic", "Slide Tackle", "Enforcer",
        "Precision Header", "Rapid", "Trickster", "Low Driven Shot",
        "Long Shot Taker", "Acrobatic Clearance", "Roulette",
    )
    playstyles = [
        name for name in playstyle_names
        if re.search(r"\b" + re.escape(name) + r"\s+Level\s+[1-3]", text, re.I)
    ]
    if playstyles:
        result["playstyles"] = playstyles[:8]
    return result


def _format_card(card: dict, detail: dict | None = None) -> str:
    detail = detail or {}
    name = detail.get("name") or card["label"].split()
    if isinstance(name, list):
        name = " ".join(name[2:]) if len(name) > 2 else " ".join(name)
    lines = [
        f"• {name} — {card['ovr']} OVR, позиция {card['position']}",
        "  Характеристики: " + ", ".join(f"{k} {card[k]}" for k in ("PAC", "SHO", "PAS", "DRI", "DEF", "PHY") if k in card)
        if any(k in card for k in ("PAC", "SHO", "PAS", "DRI", "DEF", "PHY")) else "  Групповые характеристики в списке не указаны.",
    ]
    if card.get("market_price"):
        lines.append("  Цена рынка RenderZ: " + card["market_price"])
    if detail.get("program"):
        lines.append("  Программа: " + detail["program"])
    if detail.get("nation"):
        lines.append("  Страна: " + detail["nation"])
    if detail.get("skill_moves"):
        lines.append("  Финты: " + detail["skill_moves"] + "★")
    if detail.get("strong_foot"):
        lines.append("  Сильная нога / слабая нога: " + detail["strong_foot"])
    if detail.get("height"):
        lines.append("  Рост: " + detail["height"])
    if detail.get("weight"):
        lines.append("  Вес: " + detail["weight"])
    if detail.get("work_rate"):
        lines.append("  Work rate: " + detail["work_rate"])
    if detail.get("playstyles"):
        lines.append("  PlayStyles: " + ", ".join(detail["playstyles"]))
    if detail.get("added_on"):
        lines.append("  Карточка добавлена: " + detail["added_on"])
    lines.append("  Карточка: " + card["url"])
    return "\n".join(lines)


def _extract_search_query(message: str) -> str:
    value = re.sub(r"@\w+", " ", message or "")
    value = re.sub(
        r"(?i)\b(найди|покажи|скажи|расскажи|кто|такой|это|мне|что|за|лучше|какой|какая|какое|сколько|сравни|карточка|карточку|карты|карта|игрок|игрока|овр|ovr|рейтинг|статы|характеристики|цена|стоит|сейчас|у|на|в|по|для|fc\s*mobile|fcm|фкм|фк\s*мобайл|player|players|card|cards|stats|statistics|rating|overall|price|market|rank|training|compare|who|what|is|the|of|for|in|a|an)\b",
        " ", value,
    )
    value = re.sub(r"[^\w\s'-]", " ", value)
    value = " ".join(value.split())
    return value[:80]



def _parse_rss_pubdate(value: str):
    """Parse RSS publication dates into UTC; return None for missing/invalid dates."""
    if not value:
        return None
    try:
        parsed = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except (TypeError, ValueError, OverflowError):
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


async def secondary_player_search(message: str, client) -> str:
    """Fetch recent player/card discussion links from Bing News RSS as a fallback.
    This is context only, never a source of verified card OVR/stats.
    """
    query = _extract_search_query(message)
    if len(query) < 2:
        return ""
    terms = re.sub(r"[^\w\s'-]", " ", query)
    terms = " ".join(terms.split())[:70]
    url = "https://www.bing.com/news/search?q=" + quote_plus("FC Mobile player card " + terms) + "&format=rss"
    try:
        response = await client.get(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; VasekFCMobileBot/1.0)", "Accept": "application/rss+xml,application/xml,text/xml"},
            follow_redirects=True,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        root = ET.fromstring(response.text)
        items = []
        for entry in root.findall(".//item")[:5]:
            title = (entry.findtext("title") or "").strip()
            link = (entry.findtext("link") or "").strip()
            description = re.sub(r"<[^>]+>", " ", entry.findtext("description") or "")
            description = " ".join(description.split())[:300]
            pubdate = (entry.findtext("pubDate") or "").strip()
            published = _parse_rss_pubdate(pubdate)
            if not published:
                continue
            age_seconds = (datetime.now(timezone.utc) - published).total_seconds()
            # Keep fallback leads current; tolerate small clock skew, not stale/future articles.
            if age_seconds < -2 * 3600 or age_seconds > 7 * 24 * 3600:
                continue
            if title and link:
                items.append(f"- {title} ({pubdate}): {description} Ссылка: {link}")
        if not items:
            return "Вторичный поиск Bing News: свежих результатов по карточкам не найдено."
        return (
            "ВТОРИЧНЫЙ ПОИСК ПО ПУБЛИКАЦИЯМ (Bing News RSS). Это обсуждения/публикации, "
            "а не подтверждённая карточка базы RenderZ. Не выводи из них точные OVR или статы без "
            "открытой и проверенной карточки. Ссылки для дальнейшей проверки:\n"
            + "\n".join(items)
        )
    except Exception as exc:
        log.warning("Secondary player/card search failed: %s", type(exc).__name__)
        return "Вторичный поиск публикаций тоже сейчас недоступен."


async def refresh_player_query(message: str, client) -> str:
    """Invalidate only the requested player's cached query/cards, then fetch again."""
    query = _extract_search_query(message)
    if len(query) < 2:
        return "Укажи имя игрока для обновления."
    key = query.casefold()
    aliases = {"месси":"messi","дейк":"dijk","дэйк":"dijk","роналду":"ronaldo","роналдо":"ronaldo","холанд":"haaland","мбаппе":"mbappe","беллингем":"bellingham","винисиус":"vinicius","салах":"salah","кейн":"kane","ямал":"yamal","родри":"rodri","фоден":"foden","неймар":"neymar","эссьен":"essien","руни":"rooney","фердинанд":"ferdinand","зидан":"zidane","кака":"kaka","рибери":"ribery"}
    normalized = " ".join(aliases.get(token.casefold(), _transliterate_name_token(token)) for token in query.split())
    tokens = [token for token in _search_tokens(normalized) if not token.isdigit()]
    _cache.pop(key, None)
    try:
        async with aiosqlite.connect(DB_PATH, timeout=10) as db:
            await db.execute("DELETE FROM player_card_search_cache WHERE cache_key=?", (key,))
            rows = await (await db.execute("SELECT card_url,player_name,card_json FROM player_cards")).fetchall()
            stale_urls = []
            for card_url, player_name, card_json in rows:
                try:
                    card = json.loads(card_json)
                except (TypeError, ValueError):
                    continue
                label_name = " ".join((card.get("label") or "").split()[2:])
                if tokens and all(token in _search_tokens(player_name + " " + label_name) for token in tokens):
                    stale_urls.append(card_url)
            if stale_urls:
                await db.executemany("DELETE FROM player_cards WHERE card_url=?", [(url,) for url in stale_urls])
            await db.commit()
    except Exception as exc:
        log.warning("Player cache invalidation failed: %s", type(exc).__name__)
    return await player_context(query + " player card", client)


async def compare_player_context(message: str, client) -> str:
    """Compare two exact player cards using only fields parsed from RenderZ."""
    query = _extract_search_query(message)
    mode_text = (message or "").casefold()
    mode = (
        "H2H" if re.search(r"\bh2h\b", mode_text) else
        "VSA" if re.search(r"\bvsa\b", mode_text) else
        "Manager Mode" if "manager mode" in mode_text or "менеджерский режим" in mode_text else ""
    )
    query = re.sub(r"(?i)\b(?:h2h|vsa)\b|manager\s+mode|менеджерский режим", " ", query)
    names = [
        part.strip() for part in re.split(
            r"(?i)\b(?:и|или|vs|versus|против|and|or)\b", query
        ) if _search_tokens(part)
    ]
    if len(names) != 2:
        return "Для сравнения назови ровно двух игроков: /compare Месси vs Роналду."
    selected = []
    for name in names:
        await player_context(name + " player card", client)
        cards = await _load_cached_cards(name)
        if not cards:
            return (
                "Не удалось подтвердить обе карточки в RenderZ. "
                "Сравнение не буду придумывать. Не найдено: " + name
            )
        selected.append(cards[0])

    left, right = selected
    a, b = left["card"], right["card"]
    da, db = left["detail"], right["detail"]
    def player_name(card, detail):
        return detail.get("name") or card.get("label") or "Игрок"
    def fields(card):
        return {key: card[key] for key in ("PAC", "SHO", "PAS", "DRI", "DEF", "PHY") if isinstance(card.get(key), int)}
    fa, fb = fields(a), fields(b)
    common = [key for key in ("PAC", "SHO", "PAS", "DRI", "DEF", "PHY") if key in fa and key in fb]
    lines = [
        "СРАВНЕНИЕ КАРТОЧЕК RENDERZ — значения из публичных страниц, получены "
        + time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()) + ".",
        f"1) {player_name(a, da)} — {a.get('ovr')} OVR, {a.get('position')}; {a['url']}",
        f"2) {player_name(b, db)} — {b.get('ovr')} OVR, {b.get('position')}; {b['url']}",
    ]
    if common:
        lines.append("Общие характеристики (разница указана как первый игрок минус второй):")
        for key in common:
            delta = fa[key] - fb[key]
            lines.append(f"- {key}: {fa[key]} против {fb[key]} (разница {delta:+d})")
    else:
        lines.append("У карточек нет общих числовых характеристик в списке RenderZ; числовое сравнение ограничено OVR и позицией.")
    for label, key in (("Программа", "program"), ("Финты", "skill_moves"), ("Сильная/слабая нога", "strong_foot"), ("Work rate", "work_rate")):
        va, vb = da.get(key), db.get(key)
        if va or vb:
            lines.append(f"{label}: {va or 'не указано'} / {vb or 'не указано'}")
    if mode:
        weights = {
            "H2H": {"PAC":0.25,"DRI":0.25,"SHO":0.20,"PAS":0.15,"PHY":0.10,"DEF":0.05},
            "VSA": {"OVR":0.45,"SHO":0.25,"PAC":0.15,"DRI":0.10,"PAS":0.05},
            "Manager Mode": {"PAS":0.25,"DEF":0.25,"PHY":0.20,"PAC":0.10,"DRI":0.10,"SHO":0.10},
        }[mode]
        def score(card):
            values = dict(fields(card))
            values["OVR"] = card.get("ovr")
            usable = [(key, weight) for key, weight in weights.items() if isinstance(values.get(key), int)]
            total = sum(weight for _, weight in usable)
            return (sum(values[key] * weight for key, weight in usable) / total, len(usable)) if total else (None, 0)
        score_a, count_a = score(a)
        score_b, count_b = score(b)
        lines.append("Ориентировочная оценка под режим " + mode + " (эвристика по доступным полям RenderZ, не формула игры):")
        if score_a is not None and score_b is not None and min(count_a, count_b) >= 3:
            lines.append(f"- {player_name(a, da)}: {score_a:.1f}; {player_name(b, db)}: {score_b:.1f}.")
            lines.append("Учитываются только доступные игровые показатели; схема, ранг, тренировка и личный стиль могут изменить выбор.")
        else:
            lines.append("Недостаточно общих подтверждённых полей для честной оценки. Не буду назначать победителя.")
    else:
        lines.append("Числа не определяют автоматически, кто лучше: укажи H2H, VSA или Manager Mode, позицию и стиль игры.")
    return "\n".join(lines)


def is_verified_player_context(context: str) -> bool:
    """True only when RenderZ returned at least one parsed player card."""
    return bool((context or "").startswith("ПРОВЕРЕННЫЕ ДАННЫЕ КАРТОЧЕК RENDERZ"))


def is_player_data_question(message: str) -> bool:
    text = (message or "").casefold()
    intent = re.search(
        r"(овр|\bovr\b|карточ|игрок|стат[ыи]|характеристик|ранг|прокач|трениров|цена|стоимост|сравни|лучше|"
        r"\bplayer\b|\bcards?\b|\bstats?\b|\bstatistics\b|\brating\b|\boverall\b|\bprice\b|\bmarket\b|\brank\b|\btraining\b|\bcompare\b|"
        r"месси|роналд|холанд|мбаппе|беллингем|винисиус|салах|кейн|ямал|неймар|эссьен|руни|фердинанд|"
        r"\bmessi\b|\bronald[o]?\b|\bhaaland\b|\bmbappe\b|\bbellingham\b|"
        r"\bvinicius\b|\bsalah\b|\bkane\b|\byamal\b|\bneymar\b|"
        r"\bde bruyne\b|\brodri\b|\bvan dijk\b|\bessien\b|\brooney\b|"
        r"\bferdinand\b|\bkaka\b|\beto'o\b|\bribery\b|\blahm\b|\bgarrincha\b|\bkvaratskhelia\b|\blampard\b|\bgerrard\b|\bzidane\b)",
        text,
    )
    has_card_rating = bool(re.search(r"\b(?:9[0-9]|1[0-3][0-9])\b", text))
    return bool(intent or has_card_rating)

async def _get_page(client, url: str) -> str:
    response = await client.get(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; VasekFCMobileBot/1.0)",
            "Accept": "text/html,application/xhtml+xml",
        },
        follow_redirects=True,
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    content_type = response.headers.get("content-type", "")
    if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
        raise ValueError("RenderZ вернул не HTML-страницу")
    return response.text


async def player_context(message: str, client) -> str:
    """Return source-grounded player data context, or an empty string."""
    if not is_player_data_question(message):
        return ""
    query = _extract_search_query(message)
    if len(query) < 2:
        return ""
    aliases = {
        "месси": "Messi", "роналду": "Ronaldo", "роналдо": "Ronaldo",
        "холанд": "Haaland", "холанда": "Haaland", "холанду": "Haaland",
        "мбаппе": "Mbappe", "беллингем": "Bellingham",
        "винисиус": "Vinicius", "винисиуса": "Vinicius",
        "салах": "Salah", "кейн": "Kane", "кейна": "Kane", "кейну": "Kane",
        "ямал": "Yamal", "родри": "Rodri", "сон": "Son", "фоден": "Foden",
        "неймар": "Neymar", "неймара": "Neymar", "эссьен": "Essien",
        "руни": "Rooney", "фердинанд": "Ferdinand",
        "ван": "van", "дэйк": "Dijk", "дейк": "Dijk", "де": "de", "брюйне": "Bruyne",
        "кварацхелия": "Kvaratskhelia", "кварацхелии": "Kvaratskhelia",
        "лэмпард": "Lampard", "джеррард": "Gerrard", "зидан": "Zidane",
        "кака": "Kaka", "лам": "Lahm", "рибери": "Ribery",
    }
    raw_queries = [
        part.strip() for part in re.split(r"(?i)\b(?:и|или|vs|versus|против|and|or)\b", query)
        if _search_tokens(" ".join(_transliterate_name_token(token) for token in part.split()))
    ]
    search_queries = []
    for raw_query in raw_queries:
        parts = raw_query.split()
        search_parts = [
            aliases.get(part.casefold(), _transliterate_name_token(part))
            for part in parts
        ]
        search_queries.append(" ".join(search_parts))
    if not search_queries:
        return ""
    search_query = " | ".join(search_queries)
    cache_key = query.casefold()
    async with _cache_lock:
        cached = _cache.get(cache_key)
        if cached:
            ttl = CACHE_TTL if is_verified_player_context(cached[1]) else NEGATIVE_CACHE_TTL
            if time.monotonic() - cached[0] < ttl:
                return cached[1]

    persistent_context = await _load_persistent_cache(cache_key)
    if persistent_context:
        async with _cache_lock:
            _cache[cache_key] = (time.monotonic(), persistent_context)
        return persistent_context

    # Use the public player-list page, not undocumented JSON/mobile endpoints.
    # The search parameter is a normal page URL; results are accepted only when
    # the returned visible card labels actually match the requested words.
    errors = []
    successful_fetch = False
    matched_by_query = {player_query: [] for player_query in search_queries}
    details_by_url = {}

    # Reuse cached cards first; missing names share the same bounded list-page fetches.
    for player_query in search_queries:
        cached_cards = await _load_cached_cards(player_query)
        if cached_cards:
            matched_by_query[player_query].extend(item["card"] for item in cached_cards)
            for item in cached_cards:
                details_by_url[item["card"]["url"]] = item["detail"]

    pending_queries = [
        player_query for player_query in search_queries
        if not matched_by_query[player_query]
    ]
    for page_number in range(1, MAX_SEARCH_PAGES + 1):
        if not pending_queries:
            break
        url = PLAYERS_URL if page_number == 1 else f"{PLAYERS_URL}?page={page_number}"
        try:
            page = await _get_page(client, url)
            successful_fetch = True
        except Exception as exc:
            errors.append(type(exc).__name__)
            # A page failure should not trigger a burst of requests.
            break
        for player_query in pending_queries:
            existing_urls = {card["url"] for card in matched_by_query[player_query]}
            for card in _player_links(page, player_query):
                if card["url"] not in existing_urls:
                    matched_by_query[player_query].append(card)
                    existing_urls.add(card["url"])
        if len(search_queries) > 1 and all(matched_by_query.values()):
            break
        if all(len(matched_by_query[player_query]) >= MAX_RESULTS for player_query in pending_queries):
            break

    found_query_count = sum(bool(matched_by_query[player_query]) for player_query in search_queries)
    cards_by_url = {}
    # Reserve one result for every requested player before filling remaining slots.
    for player_query in search_queries:
        if matched_by_query[player_query]:
            card = matched_by_query[player_query][0]
            cards_by_url.setdefault(card["url"], card)
    for player_query in search_queries:
        for card in matched_by_query[player_query][1:]:
            if len(cards_by_url) >= MAX_RESULTS:
                break
            cards_by_url.setdefault(card["url"], card)
    cards = list(cards_by_url.values())[:MAX_RESULTS]
    if not cards:
        if successful_fetch:
            log.info("RenderZ pages loaded but no matching public card was parsed for query=%r", query)
            context = (
                "ДАННЫЕ RENDERZ: по запросу «" + query + "» карточка не найдена среди первых "
                + str(MAX_SEARCH_PAGES) + " страниц публичного списка. "
                "Не выдумывай OVR, статы, ранг или цену. Уточни латинское написание имени, OVR или программу карты."
            )
        else:
            log.warning("RenderZ public player pages unavailable for query=%r; errors=%s", query, errors[:3])
            context = (
                "ДАННЫЕ RENDERZ: публичные страницы сейчас недоступны"
                + (" (" + ", ".join(errors[:3]) + ")" if errors else "")
                + ". Не выдумывай OVR, статы, ранг или цену; сообщи, что источник временно не ответил."
            )
        async with _cache_lock:
            _cache[cache_key] = (time.monotonic(), context)
        await _save_persistent_cache(cache_key, context)
        return context

    log.info("RenderZ parsed %s matching player card(s) for query=%r", len(cards), query)
    blocks = []
    # Fetch a bounded number of details; cached cards avoid repeat page requests.
    for card in cards[:MAX_RESULTS]:
        detail = details_by_url.get(card["url"], {})
        if not detail:
            try:
                detail_page = await _get_page(client, card["url"])
                detail = _detail_fields(detail_page)
            except Exception:
                detail = {}
        await _save_player_card(card, detail)
        blocks.append(_format_card(card, detail))

    context = (
        "ПРОВЕРЕННЫЕ ДАННЫЕ КАРТОЧЕК RENDERZ (публичные страницы; время получения — "
        + time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
        + "). Это данные конкретных версий карт, не общий OVR состава. "
        "Используй только перечисленные поля; если запрошенное поле отсутствует, прямо скажи об этом. "
        "Не достраивай ранг, тренировку или рыночную цену догадкой.\n"
        + (
            "\nНе все запрошенные имена удалось подтвердить. Не сравнивай и не додумывай отсутствующие карточки."
            if len(search_queries) > found_query_count else ""
        )
        + "\n".join(blocks)
    )
    async with _cache_lock:
        _cache[cache_key] = (time.monotonic(), context)
    await _save_persistent_cache(cache_key, context)
    return context
