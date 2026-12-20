"""Decides whether a question goes to the branch/ATM database or to the document knowledge base."""
import re

CATEGORY_WORDS = {
    "deposit": r"\b(deposit|savings?|fdr|fixed|dps|rd|recurring|account|hajj|snd|current account|interest)\b",
    "loan": r"\b(loan|loans|credit|nano|cmsme|sme|udyog|borrow|emi|installment|guarantor|collateral)\b",
    "service": r"\b(card|debit|visa|sms|e-?sheba|e-?wallet|locker|charge|fee|app|mobile|hours?|open|close|holiday)\b",
}
_PLACE = r"\b(atm|atms|booth|branch|branches)\b"
_WHERE = r"\b(where|nearest|near|nearby|closest|address|location|located|find|list|in|at|around)\b"
_TIME = r"\b(open|opening|close|closing|time|times|hours?|holiday|friday|saturday|weekend|timing)\b"
_FOLLOW_UP = r"^(and|what about|how about|also|then|is it|does it|can i|what if)\b|\b(it|its|that|this|those|them)\b"


def route(question: str) -> str:
    """'location' or 'documents'."""
    lower = question.lower()
    if re.search(_PLACE, lower) and re.search(_WHERE, lower) and not re.search(_TIME, lower):
        return "location"
    return "documents"


def category(question: str) -> str | None:
    lower = question.lower()
    scores = {name: len(re.findall(pattern, lower)) for name, pattern in CATEGORY_WORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else None


def retrieval_query(question: str, history: list | None) -> str:
    """Short follow-ups ("and the tenure?") are searched together with the previous question."""
    previous = [m["content"] for m in (history or []) if m.get("role") == "user"]
    if previous and (len(question.split()) <= 6 or re.search(_FOLLOW_UP, question.lower())):
        return f"{previous[-1]} {question}"
    return question
