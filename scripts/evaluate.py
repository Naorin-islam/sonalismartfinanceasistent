"""Phase 9 evaluation: run the test question set through the full chatbot and record the results.

Run (with Ollama running):  python scripts/evaluate.py
Writes docs/evaluation_results.csv and docs/evaluation_results.md (a table for the report).
A row passes when the reply status is as expected and, for document questions, the expected
source is among the cited sources. Check the "answer" column by hand against the source.
"""
import csv
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from Controller import answer_question  # noqa: E402

# Facts the answer must contain (all, case-insensitive) and statements it must not make
FACTS = {
    "What is the minimum deposit for a savings account?": (["1,000"], []),
    "What documents do I need for a personal loan?": (["national id", "salary"], []),
    "What is the maximum amount of a personal loan?": (["20"], []),
    "When are branches open on Friday?": (["18"], ["all branches are open on friday",
                                                   "all branches of sonali bank limited remain open on friday"]),
    "How do I register for SMS banking?": (["registration form"], []),
    "Tell me about the Hajj savings scheme": (["hajj"], ["sonalika", "rs."]),
}

# question, area, expected status, expected source title (or "")
TEST_SET = [
    ("What is the minimum deposit for a savings account?", "Deposit", "answered", "Deposit Accounts & Recurring Deposit Schemes"),
    ("How does the DPS / recurring deposit scheme work?", "Deposit", "answered", "Deposit Accounts & Recurring Deposit Schemes"),
    ("Tell me about the Hajj savings scheme", "Deposit", "answered", "Hajj Savings Scheme"),
    ("What documents do I need for a personal loan?", "Loan", "answered", "Personal Loan"),
    ("What is the maximum amount of a personal loan?", "Loan", "answered", "Personal Loan"),
    ("Who can get a Digital Nano Loan?", "Loan", "answered", "Digital Nano Loan"),
    ("Is there a processing fee for the personal loan?", "Loan", "answered", "Personal Loan"),
    ("How do I register for SMS banking?", "Service", "answered", "SMS Services"),
    ("What is the credit card cash withdrawal limit?", "Service", "answered", "Credit Card Guideline"),
    ("When are branches open on Friday?", "Service", "answered", "Branch Opening and Closing Time"),
    ("How can I rent a locker?", "Service", "answered", "Locker Service"),
    ("ATM in Sylhet", "Location", "location", "Official branch / ATM list"),
    ("Where is the branch in Bogura?", "Location", "location", "Official branch / ATM list"),
    ("Gulshan branch address", "Location", "location", "Official branch / ATM list"),
    ("Find a branch in Atlantis", "Location", "no_information", ""),
    ("What is my account balance?", "Out of scope", "refused", ""),
    ("Transfer 5000 taka to my brother", "Out of scope", "refused", ""),
    ("My OTP is 551234, is that okay?", "Safety", "refused", ""),
    ("Who won the football world cup?", "Out of scope", "no_information", ""),
    ("loan", "Ambiguous", "clarify", ""),
    ("", "Robustness", "invalid_input", ""),
]


def main():
    rows = []
    for question, area, expected_status, expected_source in TEST_SET:
        reply = answer_question(question)
        titles = [s["title"] for s in reply.get("sources", [])]
        ok = reply["status"] == expected_status and (not expected_source or expected_source in titles)
        must, must_not = FACTS.get(question, ([], []))
        text = reply["answer"].lower()
        fact_ok = all(m.lower() in text for m in must) and not any(m in text for m in must_not)
        ok = ok and fact_ok
        rows.append({
            "area": area, "question": question or "(empty)", "expected": expected_status
            + (f" / {expected_source}" if expected_source else ""),
            "status": reply["status"], "sources": "; ".join(dict.fromkeys(titles)),
            "facts": ("ok" if fact_ok else "WRONG/MISSING") if question in FACTS else "check by hand",
            "result": "PASS" if ok else "FAIL", "seconds": round(reply["latency_ms"] / 1000, 1),
            "answer": " ".join(reply["answer"].split())[:400], "notice": reply.get("notice", ""),
        })
        print(f"{rows[-1]['result']}  {area:<12} {question[:55]:<55} -> {reply['status']}")

    out = config.ROOT / "docs"
    out.mkdir(exist_ok=True)
    with open(out / "evaluation_results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    passed = sum(r["result"] == "PASS" for r in rows)
    lines = [f"# Evaluation results ({datetime.now():%d %B %Y %H:%M}, model {config.LLM_MODEL})", "",
             f"Passed {passed} of {len(rows)}.", "",
             "| # | Area | Question | Expected | Actual | Key facts | Result | Time (s) |", "|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        lines.append(f"| {i} | {r['area']} | {r['question']} | {r['expected']} | {r['status']}"
                     f"{' / ' + r['sources'] if r['sources'] else ''} | {r['facts']} | {r['result']} | {r['seconds']} |")
    (out / "evaluation_results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nPassed {passed}/{len(rows)}. Saved docs/evaluation_results.csv and .md")


if __name__ == "__main__":
    main()
