import os
import unittest

os.environ.setdefault("DB_PATH", ":memory:")
from unittest.mock import AsyncMock, patch

from app import agent


class BoundedAgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_player_query_uses_at_most_three_allowlisted_sources(self):
        with patch.object(agent, "is_player_data_question", return_value=True), \
             patch.object(agent, "player_context", new=AsyncMock(return_value="not verified")), \
             patch.object(agent, "is_verified_player_context", return_value=False), \
             patch.object(agent, "secondary_player_search", new=AsyncMock(return_value="secondary lead")), \
             patch.object(agent, "_GAME_QUERY") as game_query:
            game_query.search.return_value = True
            with patch.object(agent, "build_intel_context", new=AsyncMock(return_value="fresh news")):
                result = await agent.gather_context("Messi OVR", object())
        self.assertLessEqual(len(result["tools_used"]), agent.MAX_TOOL_CALLS)
        self.assertEqual(result["tools_used"], [
            "renderz_player_lookup", "bing_news_secondary", "fresh_fc_mobile_intel"
        ])
        self.assertFalse(result["verified_player_data"])
        self.assertIn("secondary lead", result["context"])

    async def test_non_game_chat_does_not_call_retrieval_tools(self):
        with patch.object(agent, "is_player_data_question", return_value=False), \
             patch.object(agent, "_GAME_QUERY") as game_query:
            game_query.search.return_value = False
            result = await agent.gather_context("Привет, как дела?", object())
        self.assertEqual(result["tools_used"], [])
        self.assertEqual(result["context"], "")


if __name__ == "__main__":
    unittest.main()
