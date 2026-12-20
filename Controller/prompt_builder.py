"""Phase 6: the system prompt and the grounded prompt sent to the language model."""
import config

NO_INFO_PHRASE = "I don't have that information in the Sonali Bank documents I can use."

SYSTEM_PROMPT = f"""You are the Sonali Bank PLC information assistant, an internship prototype.
You answer general questions about deposits, loans and banking services.

Follow these rules strictly:
1. Use ONLY the numbered context passages in the user message. Do not use outside knowledge.
2. If NONE of the passages answers the question, reply with exactly: "{NO_INFO_PHRASE}"
   If you can answer, do NOT add that sentence.
3. Never invent or estimate amounts, interest rates, fees, limits, dates, eligibility rules or documents.
   Copy figures exactly as written in the passages.
4. Cite the passages you used with their numbers in square brackets, for example [1] or [2][3].
5. Some passages are in Bangla. Translate the facts you use into clear English.
6. Do not ask for or accept PINs, OTPs, passwords or card numbers. Do not discuss anyone's account.
   Do not approve loans or promise eligibility; say that the branch decides.
7. Answer in English, in at most about 150 words. Use short bullet points for lists or steps.
8. If a passage is about an interest rate, fee or charge, remind the user that rates and charges change
   and should be confirmed with the branch.
9. Be precise. Keep conditions, exceptions and limits exactly as written. Never turn a statement about
   some branches, products or customers into a statement about all of them.
10. Do not draw conclusions the passages do not state. If the answer depends on days, times or
    conditions, repeat what the passage says (for example "open Sunday to Thursday, 10 AM to 5 PM")."""


def build_context(chunks: list[dict]) -> tuple[str, list[dict]]:
    """Number the chunks and keep the total size under MAX_CONTEXT_CHARS. Returns (text, used chunks)."""
    parts, used, size = [], [], 0
    for chunk in chunks:
        label = chunk.get("title", "")
        if chunk.get("section"):
            label += f" > {chunk['section']}"
        if chunk.get("page") and str(chunk.get("url", "")).lower().endswith(".pdf"):
            label += f" (page {chunk['page']})"
        text = chunk["text"]
        first, _, rest = text.partition("\n")
        if rest and chunk.get("title") and first.startswith(chunk["title"]):
            text = rest  # the heading line repeats the label
        block = f"[{len(used) + 1}] {label}\n{text}"
        if used and size + len(block) > config.MAX_CONTEXT_CHARS:
            break
        parts.append(block)
        used.append(chunk)
        size += len(block)
    return "\n\n".join(parts), used


def build_user_prompt(question: str, context: str) -> str:
    return f"Context passages:\n{context}\n\nQuestion: {question}\n\nAnswer (follow the rules, cite passages):"
