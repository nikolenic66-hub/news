import os
import unittest
from unittest.mock import AsyncMock, patch

os.environ.setdefault("DB_PATH", ":memory:")

from app import ai


class GroupMemorySummaryTests(unittest.IsolatedAsyncioTestCase):
    async def test_group_memory_can_retain_shared_non_game_context(self):
        with patch.object(ai, "_completion", new=AsyncMock(return_value="Группа обсуждает кино и совместную поездку.")) as completion:
            result = await ai.summarize("", [
                {"role": "user", "content": "Иван: В субботу давайте вместе сходим в кино."},
                {"role": "user", "content": "Пётр: Отлично, давно собирались."},
            ])
        self.assertIn("кино", result)
        prompt = completion.await_args.args[0][-1]["content"]
        self.assertIn("общего Telegram-группового чата", prompt)
        self.assertIn("совместные планы и договорённости", prompt)
        self.assertIn("Не сохраняй адреса", prompt)


class VisionPromptTests(unittest.IsolatedAsyncioTestCase):
    async def test_image_is_attached_to_latest_user_message(self):
        messages = [
            {"role": "user", "content": "Игрок: привет"},
            {"role": "user", "content": "Игрок: Какой OVR у этой карты?"},
        ]
        with patch.object(ai, "_completion", new=AsyncMock(return_value="Не могу надёжно прочитать OVR.")) as completion:
            answer = await ai.reply(messages, "обычный стиль", image_data="ZmFrZQ==", image_mime="image/jpeg")

        self.assertIn("надёжно прочитать", answer)
        sent = completion.await_args.args[0]
        self.assertEqual(len([m for m in sent if m["role"] == "user"]), 2)
        latest = sent[-1]
        self.assertIsInstance(latest["content"], list)
        self.assertIn("Какой OVR", latest["content"][0]["text"])
        self.assertIn("не пиши типовое значение вроде 90", latest["content"][0]["text"])
        self.assertEqual(latest["content"][1]["type"], "image_url")
        self.assertEqual(completion.await_args.kwargs["model"], ai.GROQ_VISION_MODEL)

    async def test_private_preference_summary_filters_non_game_and_sensitive_messages(self):
        with patch.object(ai, "_completion", new=AsyncMock(return_value="Предпочитает H2H и короткие ответы.")) as completion:
            result = await ai.summarize_user_preferences("", [
                {"role":"user","content":"В FC Mobile люблю H2H и короткие ответы."},
                {"role":"user","content":"Мой телефон +358 40 123 4567, кстати FC Mobile."},
                {"role":"user","content":"Вчера купил продукты."},
            ])
        self.assertIn("H2H", result)
        prompt = completion.await_args.args[0][-1]["content"]
        self.assertIn("люблю H2H", prompt)
        self.assertNotIn("+358 40 123 4567", prompt)
        self.assertNotIn("купил продукты", prompt)

    async def test_private_preference_summary_does_not_call_model_without_relevant_messages(self):
        with patch.object(ai, "_completion", new=AsyncMock()) as completion:
            result = await ai.summarize_user_preferences("Старое игровое предпочтение", [
                {"role":"user","content":"Просто привет"}
            ])
        self.assertEqual(result, "Старое игровое предпочтение")
        completion.assert_not_awaited()

    async def test_image_is_added_as_user_turn_when_history_ends_with_assistant(self):
        messages = [
            {"role": "user", "content": "Игрок: привет"},
            {"role": "assistant", "content": "Привет!"},
        ]
        with patch.object(ai, "_completion", new=AsyncMock(return_value="Скриншот вижу.")) as completion:
            await ai.reply(messages, "обычный стиль", image_data="ZmFrZQ==")

        sent = completion.await_args.args[0]
        self.assertEqual(sent[-1]["role"], "user")
        self.assertEqual(sent[-1]["content"][1]["type"], "image_url")


if __name__ == "__main__":
    unittest.main()
