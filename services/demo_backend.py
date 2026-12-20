"""
Built-in demo backend for the Streamlit interface.

WHY THIS EXISTS
---------------
Phase 7 (the UI) is built before Member 5's RAG backend is merged. Without a
stand-in, the interface cannot be demonstrated, and the loading / no-answer /
error states cannot be tested. This module is *only* a temporary stand-in.

IMPORTANT
---------
The answers below are deliberately generic, contain no rates, fees, phone
numbers or eligibility rules, and are labelled as sample content. Once Member 5
connects `answer_question()`, this file is never used (the adapter prefers the
real backend automatically). Nothing here may be presented as official bank
policy.

The module also implements two test triggers so the UI's failure states can be
exercised on purpose:
    "[demo:error]"  -> raises, to test the error state
    "[demo:empty]"  -> returns no_answer, to test the no-answer state
"""

from __future__ import annotations

DEMO_MESSAGE = (
    "Demo mode: this is sample content from the built-in stand-in backend, "
    "not an answer retrieved from the approved document set."
)

_DEPOSIT_KEYWORDS = (
    "deposit",
    "savings",
    "saving",
    "fixed deposit",
    "fd",
    "current account",
    "account",
    "scheme",
    "interest",
)
_LOAN_KEYWORDS = (
    "loan",
    "credit",
    "borrow",
    "mortgage",
    "finance",
    "sme",
    "personal loan",
    "installment",
    "emi",
)
_SERVICE_KEYWORDS = (
    "service",
    "mobile banking",
    "internet banking",
    "online banking",
    "card",
    "debit",
    "cheque",
    "remittance",
    "transfer",
    "locker",
)
_LOCATION_KEYWORDS = (
    "branch",
    "atm",
    "location",
    "address",
    "district",
    "thana",
    "near me",
    "nearest",
    "dhaka",
    "chittagong",
    "chattogram",
    "khulna",
    "rajshahi",
    "sylhet",
    "barishal",
    "rangpur",
    "mymensingh",
)

ANSWERS: dict[str, dict] = {
    "deposit": {
        "answer": (
            "Sonali Bank offers a range of deposit products for individuals and "
            "organisations, typically including savings accounts, current "
            "accounts and term/fixed deposits.\n\n"
            "- **Savings account** — for everyday personal savings.\n"
            "- **Current account** — for frequent business transactions.\n"
            "- **Term / fixed deposit** — money kept for an agreed period.\n\n"
            "Account opening usually requires standard identification and "
            "photographs; exact requirements, minimum balances, profit rates and "
            "tenures must be confirmed from the official product circular or the "
            "branch."
        ),
        "sources": [
            {
                "title": "Sample: Deposit products overview",
                "page": 1,
                "category": "deposit",
                "snippet": "Placeholder summary of deposit account categories.",
            }
        ],
    },
    "loan": {
        "answer": (
            "Sonali Bank provides both retail and business credit facilities. "
            "Common categories in the public product list include personal "
            "loans, home loans, and SME/business finance.\n\n"
            "General steps for any loan enquiry:\n\n"
            "1. Confirm the product and purpose of the financing.\n"
            "2. Check the published eligibility and required documents.\n"
            "3. Submit the application at a branch with supporting papers.\n"
            "4. The branch assesses the application — approval is never automatic.\n\n"
            "Eligibility conditions, margins, charges and repayment terms change "
            "over time, so always verify them with the official circular."
        ),
        "sources": [
            {
                "title": "Sample: Loan products overview",
                "page": 2,
                "category": "loan",
                "snippet": "Placeholder summary of retail and SME loan categories.",
            }
        ],
    },
    "service": {
        "answer": (
            "Alongside deposit and loan products, the bank provides everyday "
            "banking services such as account services, card services, "
            "remittance and digital/mobile banking.\n\n"
            "- **Cards** — debit and other card services; report a lost card to "
            "the bank immediately.\n"
            "- **Digital banking** — mobile and internet banking for permitted "
            "transactions.\n"
            "- **Remittance & transfers** — domestic and foreign remittance "
            "channels.\n"
            "- **Other services** — cheque handling, statements and locker "
            "facilities where available.\n\n"
            "Service availability, charges and enrolment steps vary by branch and "
            "product, so confirm details from an official source."
        ),
        "sources": [
            {
                "title": "Sample: Banking services overview",
                "page": 1,
                "category": "service",
                "snippet": "Placeholder summary of customer service categories.",
            }
        ],
    },
    "location": {
        "answer": (
            "Branch and ATM details are kept in the project's structured location "
            "database (built by Member 2), not in the document collection.\n\n"
            "You can ask by **branch name**, **district**, or **address area**, "
            "for example: *\"Sonali Bank branch in Dhaka\"* or *\"ATM in "
            "Rajshahi\"*.\n\n"
            "In this demo build the lookup is a placeholder. In the integrated "
            "build the same question returns matching branch/ATM records with "
            "address and contact fields from the validated database."
        ),
        "sources": [
            {
                "title": "Sample: Branch & ATM locator",
                "page": None,
                "category": "location",
                "snippet": "Placeholder pointer to the structured branch/ATM data.",
            }
        ],
    },
}

OUT_OF_SCOPE_HINTS = (
    "balance",
    "transaction history",
    "my account",
    "loan approval status",
    "transfer money",
    "password",
    "pin",
    "otp",
    "nid number",
)


def _match_topic(question: str) -> str | None:
    text = f" {question.lower().strip()} "
    # Location first: "branch account" should be treated as a location query.
    for topic, keywords in (
        ("location", _LOCATION_KEYWORDS),
        ("loan", _LOAN_KEYWORDS),
        ("service", _SERVICE_KEYWORDS),
        ("deposit", _DEPOSIT_KEYWORDS),
    ):
        if any(keyword in text for keyword in keywords):
            return topic
    return None


def answer_question(question: str) -> dict:
    """Demo stand-in with the same contract as Member 5's backend."""
    text = (question or "").strip()
    lowered = text.lower()

    if "[demo:error]" in lowered:
        raise RuntimeError("Simulated backend failure (demo:error trigger).")

    if "[demo:empty]" in lowered:
        return {
            "answer": "",
            "sources": [],
            "status": "no_answer",
            "message": "Demo trigger: simulated empty retrieval result.",
        }

    if any(hint in lowered for hint in OUT_OF_SCOPE_HINTS):
        return {
            "answer": (
                "I can only share general public information about Sonali Bank "
                "products and services. I cannot access customer accounts, "
                "balances, transactions, card PINs or loan approval status.\n\n"
                "For anything related to your own account, please contact the "
                "bank through its official channels or visit a branch."
            ),
            "sources": [],
            "status": "ok",
            "message": DEMO_MESSAGE,
        }

    topic = _match_topic(text)
    if topic is None:
        return {
            "answer": "",
            "sources": [],
            "status": "no_answer",
            "message": (
                "I could not match that question to deposits, loans, banking "
                "services or branch/ATM locations. Try one of the sample "
                "questions, or rephrase using one of those topics."
            ),
        }

    entry = ANSWERS[topic]
    return {
        "answer": entry["answer"],
        "sources": entry["sources"],
        "status": "ok",
        "message": DEMO_MESSAGE,
    }
