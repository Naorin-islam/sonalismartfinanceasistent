"""Phase 6 answer rules that run BEFORE retrieval: input checks and scope limits.

The chatbot is informational only. It never handles secrets, account data, transactions or
credit decisions, and it says so instead of guessing.
"""
import re

import config

SECRET_WARNING = ("Please do not share your PIN, OTP, password, CVV or card number here, or with anyone. "
                  "Sonali Bank never asks for them. If you have shared them by mistake, contact your branch "
                  "or the bank's helpline at once to block the card or account.")

ACCOUNT_REFUSAL = ("I can only give general information from Sonali Bank's published documents. I cannot see "
                   "accounts, balances, statements or transactions, and I cannot transfer money, make payments "
                   "or approve loans. For your own account, please use Sonali eSheba / e-Wallet, SMS banking, "
                   "or visit your branch.")

ISLAMI_NOTICE = ("Sonali Bank's Islami banking page had no published content when my documents were collected, "
                 "so I don't have information on it. " + config.OFFICIAL_CONTACT)

BROAD_REPLY = ("Could you be a little more specific? For example:\n"
               "- *What documents do I need for a personal loan?*\n"
               "- *What is the minimum deposit for a savings account?*\n"
               "- *How do I register for SMS banking?*\n"
               "- *ATM in Sylhet* or *branch in Bogura*")

GREETING_REPLY = ("Hello! I am the Sonali Bank information assistant (internship prototype). I answer general "
                  "questions about **deposits, loans and services** from the bank's published documents, and I "
                  "can find **branches and ATMs**. I cannot access accounts. How can I help?")

_SECRET_WORDS = r"\b(pin|otp|password|passcode|cvv|cvc)\b"
_CARD_NUMBER = r"\b(?:\d[ -]?){13,19}\b"
_GREETINGS = {"hi", "hello", "hey", "salam", "assalamu alaikum", "assalamualaikum", "good morning",
              "good afternoon", "good evening", "thanks", "thank you", "who are you", "what can you do"}
_BROAD = {"loan", "loans", "deposit", "deposits", "service", "services", "account", "accounts", "bank",
          "banking", "info", "information", "help", "card", "cards", "tell me everything", "everything",
          "tell me about sonali bank", "sonali bank"}
_QUESTION_START = r"^(how|can|could|where|what are the|what is the process|is it possible|do i need|which)\b"


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s']", " ", text.lower())).strip()


def check(question: str) -> dict | None:
    """Return a ready reply dict when the question must not go to retrieval, else None."""
    text = (question or "").strip()
    if not text:
        return {"status": "invalid_input", "route": "safety", "answer": "Please type a question."}
    if len(text) > config.MAX_QUESTION_CHARS:
        return {"status": "invalid_input", "route": "safety",
                "answer": f"Please keep your question under {config.MAX_QUESTION_CHARS} characters."}
    lower = text.lower()
    norm = normalise(text)

    # 1. Secrets: a PIN/OTP word next to digits, or anything that looks like a card number
    if (re.search(_SECRET_WORDS, lower) and re.search(r"\d{4,}", text)) or re.search(_CARD_NUMBER, text):
        return {"status": "refused", "route": "safety", "answer": SECRET_WARNING}

    # 2. Account data, transactions and credit decisions (out of scope for an information bot)
    asks_how = re.search(_QUESTION_START, norm)
    personal_data = re.search(r"\b(what s|what is|whats|show|tell me|give me|check)\b.*\bmy\b.*"
                              r"\b(balance|transactions?|statement|loan status|account status|account number)\b", norm)
    action = re.search(r"^(please )?(transfer|send|pay|withdraw|deposit|approve|sanction|open|close)\b"
                       r".*\b(my|me|for me|tk|taka|bdt|\d+)\b", norm)
    decision = re.search(r"\b(will|would|can) (i|you)\b.*\b(get|approve|sanction|give)\b.*\bloan\b", norm) or \
        re.search(r"\bapprove my loan\b|\bmy loan (be )?approved\b", norm)
    if (personal_data or decision or action) and not (asks_how and not decision):
        return {"status": "refused", "route": "safety", "answer": ACCOUNT_REFUSAL}

    # 3. Small talk
    if norm in _GREETINGS:
        return {"status": "answered", "route": "small_talk", "answer": GREETING_REPLY}

    # 4. Too broad to retrieve anything useful
    if norm in _BROAD:
        return {"status": "clarify", "route": "safety", "answer": BROAD_REPLY}

    # 5. Topics with no published content
    if re.search(r"\bislam(i|ic)\b", lower):
        return {"status": "no_information", "route": "safety", "answer": ISLAMI_NOTICE}
    return None
