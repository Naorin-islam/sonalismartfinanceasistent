"""
Unit tests for the frontend/backend boundary (no Streamlit required).

Run from the project root:
    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import time
import unittest
from types import SimpleNamespace

import config
import services.backend_client as bc


class NormaliseResultTests(unittest.TestCase):
    def test_plain_string(self):
        response = bc.normalise_result("  Hello there  ")
        self.assertEqual(response.answer, "Hello there")
        self.assertEqual(response.status, bc.STATUS_OK)

    def test_contract_dict_with_sources(self):
        raw = {
            "answer": "A savings account is for personal savings.",
            "sources": [
                {
                    "title": "Deposit policy",
                    "page": "4",
                    "category": "deposit",
                    "score": "0.82",
                }
            ],
            "status": "ok",
        }
        response = bc.normalise_result(raw)
        self.assertEqual(response.status, bc.STATUS_OK)
        self.assertEqual(len(response.sources), 1)
        self.assertEqual(response.sources[0].page, 4)
        self.assertAlmostEqual(response.sources[0].score, 0.82)
        self.assertIn("Deposit policy", response.sources[0].label)

    def test_empty_answer_becomes_no_answer(self):
        response = bc.normalise_result({"answer": "", "sources": []})
        self.assertEqual(response.status, bc.STATUS_NO_ANSWER)

    def test_explicit_error_status_is_kept(self):
        response = bc.normalise_result({"status": "error", "message": "model down"})
        self.assertEqual(response.status, bc.STATUS_ERROR)
        self.assertEqual(response.message, "model down")

    def test_tuple_shape(self):
        response = bc.normalise_result(("An answer", ["doc.pdf"]))
        self.assertEqual(response.answer, "An answer")
        self.assertEqual(response.sources[0].title, "doc.pdf")

    def test_object_shape_with_metadata(self):
        raw = SimpleNamespace(
            answer="Object answer",
            sources=[SimpleNamespace(metadata={"page": 7}, page_content="chunk text")],
            status="ok",
        )
        response = bc.normalise_result(raw)
        self.assertEqual(response.answer, "Object answer")
        self.assertEqual(response.sources[0].page, 7)

    def test_garbage_shape_is_no_answer(self):
        response = bc.normalise_result(None)
        self.assertEqual(response.status, bc.STATUS_NO_ANSWER)


class ValidateQuestionTests(unittest.TestCase):
    def test_empty_question_rejected(self):
        self.assertIsNotNone(bc.validate_question("   "))

    def test_overlong_question_rejected(self):
        self.assertIsNotNone(bc.validate_question("x" * (config.MAX_MESSAGE_CHARS + 1)))

    def test_normal_question_accepted(self):
        self.assertIsNone(bc.validate_question("What is a fixed deposit?"))


class DemoBackendTests(unittest.TestCase):
    def test_deposit_question_is_answered_with_source(self):
        response = bc.ask("What types of deposit accounts are available?", prefer_demo=True)
        self.assertEqual(response.status, bc.STATUS_OK)
        self.assertTrue(response.answer)
        self.assertGreaterEqual(len(response.sources), 1)
        self.assertEqual(response.engine, "Demo backend")

    def test_location_question_routes_to_location(self):
        response = bc.ask("Where is a branch in Dhaka?", prefer_demo=True)
        self.assertEqual(response.status, bc.STATUS_OK)
        self.assertIn("branch", response.sources[0].title.lower())

    def test_unrelated_question_returns_no_answer(self):
        response = bc.ask("How do I bake sourdough bread?", prefer_demo=True)
        self.assertEqual(response.status, bc.STATUS_NO_ANSWER)

    def test_out_of_scope_question_is_refused_safely(self):
        response = bc.ask("Show me my account balance and last transactions", prefer_demo=True)
        self.assertEqual(response.status, bc.STATUS_OK)
        self.assertIn("cannot access", response.answer.lower())

    def test_demo_error_trigger(self):
        response = bc.ask("[demo:error]", prefer_demo=True)
        self.assertEqual(response.status, bc.STATUS_ERROR)
        self.assertIn("failed", response.message.lower())

    def test_demo_empty_trigger(self):
        response = bc.ask("[demo:empty]", prefer_demo=True)
        self.assertEqual(response.status, bc.STATUS_NO_ANSWER)

    def test_empty_input_is_not_sent_to_backend(self):
        response = bc.ask("")
        self.assertEqual(response.status, bc.STATUS_ERROR)
        self.assertIn("type a question", response.message.lower())


class BackendPlugInTests(unittest.TestCase):
    """Simulate Member 5's module to prove the handoff works."""

    def setUp(self):
        self._original = bc._BACKEND
        bc._BACKEND = None

    def tearDown(self):
        bc._BACKEND = self._original

    def test_connected_backend_is_used_instead_of_demo(self):
        bc._BACKEND = (
            lambda question: {"answer": f"real backend saw: {question}", "sources": []},
            "fake.answer_question",
            "test double",
        )
        response = bc.ask("hello")
        self.assertEqual(response.status, bc.STATUS_OK)
        self.assertIn("real backend", response.answer)
        self.assertEqual(response.engine, "fake.answer_question")

    def test_backend_exception_becomes_error_status(self):
        def boom(_question):
            raise RuntimeError("model not loaded")

        bc._BACKEND = (boom, "fake.boom", "test double")
        response = bc.ask("hello")
        self.assertEqual(response.status, bc.STATUS_ERROR)
        self.assertIn("model not loaded", response.message)

    def test_keyword_only_signature_is_supported(self):
        def backend(*, question: str):
            return "keyword-only ok"

        bc._BACKEND = (backend, "fake.kwonly", "test double")
        response = bc.ask("hello")
        self.assertEqual(response.answer, "keyword-only ok")

    def test_extra_required_argument_reports_clear_error(self):
        def backend(question: str, customer_id: str):
            return question

        bc._BACKEND = (backend, "fake.bad", "test double")
        response = bc.ask("hello")
        self.assertEqual(response.status, bc.STATUS_ERROR)
        self.assertIn("required arguments", response.message)

    def test_timeout_protects_the_ui(self):
        def slow(_question):
            time.sleep(3)
            return "too late"

        original_timeout = config.BACKEND_TIMEOUT_SECONDS
        config.BACKEND_TIMEOUT_SECONDS = 1
        try:
            bc._BACKEND = (slow, "fake.slow", "test double")
            started = time.perf_counter()
            response = bc.ask("hello")
            elapsed = time.perf_counter() - started
        finally:
            config.BACKEND_TIMEOUT_SECONDS = original_timeout

        self.assertEqual(response.status, bc.STATUS_ERROR)
        self.assertIn("did not respond", response.message)
        self.assertLess(elapsed, 2.5)


class ConfigTests(unittest.TestCase):
    def test_all_four_topics_have_sample_questions(self):
        for topic in ("deposit", "loan", "service", "location"):
            self.assertIn(topic, config.SAMPLE_QUESTIONS)
            self.assertGreaterEqual(len(config.SAMPLE_QUESTIONS[topic]), 2)

    def test_starter_questions_cover_four_topics(self):
        self.assertEqual(len(config.STARTER_QUESTIONS), 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
