import base64
import os
import io
import unittest

os.environ.setdefault("DB_PATH", ":memory:")
from unittest.mock import AsyncMock, patch

from PIL import Image

from app import ai


def sample_image():
    image = Image.new("RGB", (800, 1200), "white")
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


class VisionPipelineTests(unittest.IsolatedAsyncioTestCase):
    async def test_crop_builder_returns_four_bounded_image_tiles(self):
        parts = ai._image_crop_parts(sample_image())
        self.assertEqual(len(parts), 4)
        self.assertTrue(all(part["type"] == "image_url" for part in parts))
        self.assertTrue(all(part["image_url"]["url"].startswith("data:image/jpeg;base64,") for part in parts))

    async def test_reply_runs_extraction_then_crop_verification(self):
        with patch.object(ai, "_completion", new=AsyncMock(side_effect=[
            "Черновик: ST Messi 115 OVR, уверенность medium",
            "Проверка: ST Messi 115 OVR, цифры читаются уверенно",
        ])) as completion:
            result = await ai.reply(
                [{"role": "user", "content": "Проверь мой состав"}],
                "естественный стиль",
                image_data=sample_image(),
            )
        self.assertIn("Проверка", result)
        self.assertEqual(completion.await_count, 2)
        second_messages = completion.await_args_list[1].args[0]
        image_parts = [
            part for message in second_messages
            for part in (message.get("content") if isinstance(message.get("content"), list) else [])
            if part.get("type") == "image_url"
        ]
        self.assertEqual(len(image_parts), 4)
        self.assertIn("Черновик", second_messages[-1]["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
