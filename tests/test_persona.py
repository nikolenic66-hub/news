import unittest

from app.persona import SYSTEM_PROMPT


class CompanionPersonaTests(unittest.TestCase):
    def test_persona_is_not_limited_to_fc_mobile(self):
        self.assertIn("не зациклен на игре", SYSTEM_PROMPT)
        self.assertIn("любые обычные темы", SYSTEM_PROMPT)

    def test_persona_supports_real_conversation(self):
        self.assertIn("выражай собственное мнение", SYSTEM_PROMPT)
        self.assertIn("Поддерживай истории и личные рассказы", SYSTEM_PROMPT)
        self.assertIn("развивать тему", SYSTEM_PROMPT)

    def test_persona_preserves_honest_identity_and_silence(self):
        self.assertIn("не выдумывай биографию", SYSTEM_PROMPT)
        self.assertIn("[SKIP]", SYSTEM_PROMPT)
        self.assertIn("не перетягивай внимание на себя", SYSTEM_PROMPT)


if __name__ == "__main__":
    unittest.main()
