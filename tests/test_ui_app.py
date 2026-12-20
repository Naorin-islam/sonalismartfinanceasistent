"""
UI tests driven by Streamlit's AppTest harness.

These run the real app.py script headlessly. They are skipped automatically when
Streamlit is not installed, so `python -m unittest discover -s tests` still works
on a bare Python environment.

Run with the project venv:
    ./.venv/Scripts/python.exe -m unittest tests.test_ui_app -v
"""

from __future__ import annotations

import os
import unittest
from pathlib import Path

import services.backend_client as backend_client

ROOT = Path(__file__).resolve().parents[1]

try:
    from streamlit.testing.v1 import AppTest

    HAS_APP_TEST = True
except Exception:  # streamlit missing or version without AppTest
    HAS_APP_TEST = False


def _button(at, key: str):
    for button in at.button:
        if getattr(button, "key", None) == key:
            return button
    return None


@unittest.skipUnless(HAS_APP_TEST, "Streamlit AppTest not available")
class ChatUITests(unittest.TestCase):
    def setUp(self):
        os.environ["SONALI_DEMO_MODE"] = "1"
        backend_client.reset_backend_cache()

    def load(self) -> "AppTest":
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
        app.run()
        return app

    def ask(self, app, question: str):
        app.chat_input[0].set_value(question).run()
        return app

    # ------------------------------------------------------------------ #
    # Launch
    # ------------------------------------------------------------------ #

    def test_app_launches_without_exception(self):
        app = self.load()
        self.assertEqual(list(app.exception), [])
        self.assertEqual(app.session_state["messages"], [])
        rendered = " ".join(str(m.value) for m in app.markdown)
        self.assertIn("Sonali Bank AI Assistant", rendered)
        self.assertIn("Demo mode", rendered)

    def test_starter_suggestions_are_rendered(self):
        app = self.load()
        keys = [getattr(button, "key", "") for button in app.button]
        starter_keys = [key for key in keys if key.startswith("empty_")]
        self.assertEqual(len(starter_keys), 4)

    # ------------------------------------------------------------------ #
    # Conversation
    # ------------------------------------------------------------------ #

    def test_question_is_answered_with_sources(self):
        app = self.ask(self.load(), "What types of deposit accounts are available?")
        messages = app.session_state["messages"]
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["role"], "user")
        self.assertEqual(messages[1]["role"], "assistant")
        self.assertEqual(messages[1]["status"], "ok")
        self.assertTrue(messages[1]["content"])
        self.assertGreaterEqual(len(messages[1]["sources"]), 1)
        self.assertIsInstance(messages[1]["latency_ms"], int)

    def test_sidebar_sample_question_is_sent(self):
        app = self.load()
        button = _button(app, "sample_loan_0")
        self.assertIsNotNone(button)
        button.click().run()
        messages = app.session_state["messages"]
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["role"], "user")
        self.assertEqual(messages[1]["status"], "ok")

    def test_empty_state_suggestion_is_sent(self):
        app = self.load()
        button = _button(app, "empty_0")
        self.assertIsNotNone(button)
        button.click().run()
        self.assertEqual(len(app.session_state["messages"]), 2)

    def test_history_survives_sidebar_interaction(self):
        app = self.ask(self.load(), "Where is a branch in Dhaka?")
        app.run()
        messages = app.session_state["messages"]
        self.assertEqual(len(messages), 2)
        # Replay must not duplicate stored messages.
        self.assertEqual(messages[0]["role"], "user")

    def test_clear_chat_resets_history(self):
        app = self.ask(self.load(), "What loan products are available?")
        self.assertEqual(len(app.session_state["messages"]), 2)
        clear = _button(app, "sb_clear")
        self.assertIsNotNone(clear)
        clear.click().run()
        self.assertEqual(app.session_state["messages"], [])
        keys = [getattr(button, "key", "") for button in app.button]
        self.assertEqual(len([key for key in keys if key.startswith("empty_")]), 4)

    # ------------------------------------------------------------------ #
    # States
    # ------------------------------------------------------------------ #

    def test_no_answer_state(self):
        app = self.ask(self.load(), "How do I bake sourdough bread?")
        message = app.session_state["messages"][1]
        self.assertEqual(message["status"], "no_answer")
        rendered = " ".join(str(m.value) for m in app.markdown)
        self.assertIn("couldn't answer", rendered)

    def test_error_state_shows_retry(self):
        app = self.ask(self.load(), "[demo:error]")
        message = app.session_state["messages"][1]
        self.assertEqual(message["status"], "error")
        self.assertGreaterEqual(len(app.error), 1)
        self.assertIsNotNone(_button(app, "retry_1"))

    def test_retry_does_not_duplicate_user_message(self):
        app = self.ask(self.load(), "[demo:error]")
        retry = _button(app, "retry_1")
        retry.click().run()
        messages = app.session_state["messages"]
        user_messages = [m for m in messages if m["role"] == "user"]
        self.assertEqual(len(user_messages), 1)
        self.assertEqual(messages[-1]["status"], "error")

    def test_out_of_scope_question_is_refused(self):
        app = self.ask(self.load(), "Show me my account balance and transactions")
        message = app.session_state["messages"][1]
        self.assertEqual(message["status"], "ok")
        self.assertIn("cannot access", message["content"].lower())

    def test_validation_rejects_empty_and_overlong_input(self):
        app = self.load()
        app.chat_input[0].set_value("   ").run()
        self.assertEqual(app.session_state["messages"], [])
        app.chat_input[0].set_value("x" * 1200).run()
        self.assertEqual(app.session_state["messages"], [])

    # ------------------------------------------------------------------ #
    # Export
    # ------------------------------------------------------------------ #

    def test_transcript_download_appears_after_chat(self):
        app = self.ask(self.load(), "What banking services are available?")
        downloads = app.download_button
        self.assertGreaterEqual(len(downloads), 1)
        self.assertIn("Download transcript", downloads[0].label)

        from ui import components

        transcript = components.build_transcript(app.session_state["messages"])
        self.assertIn("chat transcript", transcript)
        self.assertIn("**Assistant:**", transcript)
        self.assertIn("source:", transcript)


if __name__ == "__main__":
    unittest.main(verbosity=2)
