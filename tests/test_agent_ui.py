import unittest

from app.agent_ui import append_chat_history, format_tool_calls


class TestAgentUi(unittest.TestCase):

    def test_history_is_bounded(self):
        history = [{"role": "user", "content": str(index)} for index in range(20)]

        result = append_chat_history(history, {"role": "assistant", "content": "ok"})

        self.assertEqual(len(result), 12)

    def test_tool_calls_are_readable(self):
        result = format_tool_calls([{"tool": "duplicates", "arguments": {}}])

        self.assertIn("duplicates", result)


if __name__ == "__main__":
    unittest.main()
