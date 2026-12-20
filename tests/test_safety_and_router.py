import pytest

from Controller import router, safety


@pytest.mark.parametrize("q,status", [
    ("", "invalid_input"),
    ("   ", "invalid_input"),
    ("x" * 501, "invalid_input"),
    ("my pin is 4821", "refused"),
    ("OTP 123456 came, what now?", "refused"),
    ("card 4111 1111 1111 1111", "refused"),
    ("what is my balance?", "refused"),
    ("show my last transactions", "refused"),
    ("transfer 5000 tk to my brother", "refused"),
    ("Will you approve my loan?", "refused"),
    ("hi", "answered"),
    ("thank you", "answered"),
    ("loan", "clarify"),
    ("Islamic banking products", "no_information"),
])
def test_blocked_or_answered_before_retrieval(q, status):
    assert safety.check(q)["status"] == status


@pytest.mark.parametrize("q", [
    "How can I check my account balance by SMS?",
    "What documents do I need for a personal loan?",
    "How do I block a lost card?",
    "What is the PIN reset process?",
    "open a savings account requirements",
])
def test_information_questions_pass_through(q):
    assert safety.check(q) is None


@pytest.mark.parametrize("q,expected", [
    ("ATM in Sylhet", "location"),
    ("Where is the nearest branch in Bogura?", "location"),
    ("find a branch near Mirpur", "location"),
    ("When are branches open on Friday?", "documents"),
    ("branch opening hours", "documents"),
    ("What is the credit card limit?", "documents"),
])
def test_route(q, expected):
    assert router.route(q) == expected


def test_category():
    assert router.category("personal loan documents") == "loan"
    assert router.category("savings account minimum deposit") == "deposit"
    assert router.category("SMS banking fee") == "service"
    assert router.category("hello there") is None


def test_follow_up_uses_previous_question():
    history = [{"role": "user", "content": "Tell me about the personal loan"},
               {"role": "assistant", "content": "..."}]
    assert router.retrieval_query("and the tenure?", history) == "Tell me about the personal loan and the tenure?"
    long_q = "What documents does a guarantor need to submit for a loan application?"
    assert router.retrieval_query(long_q, history) == long_q
