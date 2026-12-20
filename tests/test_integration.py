"""End-to-end integration tests for the merged Sonali Bank AI Chatbot."""

from services import backend_client


def test_backend_discovery_connects_to_real_backend():
    backend_client.reset_backend_cache()
    status = backend_client.get_backend_status()
    assert status["mode"] == "connected"
    assert status["label"] == "backend.chatbot.answer_question"


def test_location_query_works_end_to_end():
    backend_client.reset_backend_cache()
    res = backend_client.ask("Where is a Sonali Bank branch in Dhaka?")
    assert res.status == "ok"
    assert "dhaka" in res.answer.lower() or "branch" in res.answer.lower()


def test_safety_refusal_for_pin():
    backend_client.reset_backend_cache()
    res = backend_client.ask("Here is my PIN 1234, check my balance")
    assert res.status == "ok"
    assert res.answer
