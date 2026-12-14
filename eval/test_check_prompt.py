"""Run with python3 -B -m unittest discover -s eval."""
import re
import unittest
from pathlib import Path

from check_prompt import lint_prompt


class PromptFormats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guide = Path(__file__).resolve().parents[1] / "ai_operator_guide.md"
        section = guide.read_text(encoding="utf-8").split("## 8. Петля", 1)[1]
        cls.example = re.findall(r"```text\n(.*?)\n```", section, re.S)[-1]
        cls.body, cls.negative = cls.example.split("\n\nNegative prompt:\n")

    def test_flow_guide(self):
        for newline in ("\n", "\r\n"):
            prompt = self.example.replace("\n", newline)
            self.assertEqual(lint_prompt(prompt, model="flow"), ([], []))

    def test_kling_uses_separate_fields(self):
        self.assertEqual(lint_prompt(self.body), ([], []))
        self.assertTrue(lint_prompt(self.example)[0])

    def test_flow_requires_one_complete_block(self):
        for text in (self.body, self.body + "\nNegative prompt:",
                     "Negative prompt:\nflicker", self.example * 2,
                     self.example + "\nNegative prompt:\nzoom",
                     self.example + ", частицы"):
            with self.subTest(text=text):
                self.assertTrue(lint_prompt(text, model="flow")[0])

    def test_constraints_do_not_hide_body_errors(self):
        for text in ("Flicker. " + self.example,
                     self.example.replace("Static locked camera.", "")):
            self.assertTrue(lint_prompt(text, model="flow")[0])

    def test_camera_motion_is_explicit(self):
        self.assertTrue(lint_prompt(self.body, camera_moves=True)[0])
        moving = self.body.replace("Static locked camera.", "The camera moves closer.")
        self.assertFalse(lint_prompt(moving, camera_moves=True)[0])
