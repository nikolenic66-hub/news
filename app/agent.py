"""Bounded deterministic retrieval orchestration for Vasek.

The model never chooses arbitrary URLs or executes arbitrary tools. This router
selects from a small allow-list, caps retrieval at three calls, and labels
unverified leads separately from source-grounded player-card data.
"""
import re

from .monitor import build_intel_context
from .renderz import (
    is_player_data_question,
    is_verified_player_context,
    player_context,
    secondary_player_search,
)

MAX_TOOL_CALLS = 3
_GAME_QUERY = re.compile(
    r"fc\s*mobile|фк\s*мобайл|промокод|\bкод\b|карточк|овр|состав|"
    r"событи|обновлени|патч|тактик|мета|игрок|награ|магазин|обмен|"
    r"что сейчас|сегодня|последн|свеже|актуальн",
    re.IGNORECASE,
)


async def gather_context(query: str, client):
    """Run a bounded retrieval plan and return context plus an auditable tool trace."""
    query = (query or "").strip()
    if not query:
        return {"context": "", "tools_used": [], "verified_player_data": False}
    tools_used = []
    blocks = []
    verified_player_data = False

    if is_player_data_question(query) and len(tools_used) < MAX_TOOL_CALLS:
        tools_used.append("renderz_player_lookup")
        try:
            player = await player_context(query, client)
        except Exception:
            player = "RenderZ lookup failed; exact player fields are unverified."
        if player:
            blocks.append(player)
        verified_player_data = is_verified_player_context(player)

        if not verified_player_data and len(tools_used) < MAX_TOOL_CALLS:
            tools_used.append("bing_news_secondary")
            try:
                secondary = await secondary_player_search(query, client)
            except Exception:
                secondary = "Secondary publication search failed."
            if secondary:
                blocks.append(secondary)

    if _GAME_QUERY.search(query) and len(tools_used) < MAX_TOOL_CALLS:
        tools_used.append("fresh_fc_mobile_intel")
        try:
            intel = await build_intel_context(query, client)
        except Exception:
            intel = "Свежие данные FC Mobile сейчас недоступны; не считай старые сведения актуальными."
        if intel:
            blocks.append(intel)

    if not tools_used:
        return {"context": "", "tools_used": [], "verified_player_data": False}

    trace = (
        "ПЛАН ПОИСКА ВАСЬКА: выполнено инструментов "
        + str(len(tools_used)) + "/" + str(MAX_TOOL_CALLS)
        + "; источники: " + (", ".join(tools_used) if tools_used else "не требовались")
        + "; точные данные карточки RenderZ: "
        + ("подтверждены" if verified_player_data else "не подтверждены")
        + ". Не выдавай вторичные публикации за карточные характеристики."
    )
    return {
        "context": (trace + "\n\n" + "\n\n".join(blocks))[:12000],
        "tools_used": tools_used,
        "verified_player_data": verified_player_data,
    }
