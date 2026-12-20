"""Phase 5: the local language model, served by Ollama (default model: qwen2.5:7b).

generate(system, user) -> str. Raises LLMUnavailable with a clear message when Ollama is not
running, the model is not pulled, or the call times out, so the backend can show a safe fallback.
"""
import config


class LLMUnavailable(RuntimeError):
    """Ollama is not reachable, the model is missing, or the call failed."""


def generate(system: str, user: str, model=None, temperature=None, timeout=None) -> str:
    import requests

    model = model or config.LLM_MODEL
    try:
        response = requests.post(
            f"{config.OLLAMA_URL}/api/chat",
            json={
                "model": model,
                "stream": False,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "options": {
                    "temperature": config.LLM_TEMPERATURE if temperature is None else temperature,
                    "num_predict": config.LLM_MAX_TOKENS,
                },
            },
            timeout=timeout or config.LLM_TIMEOUT_SECONDS,
        )
    except requests.exceptions.ConnectionError as error:
        raise LLMUnavailable("Ollama is not running. Start the Ollama app, then try again.") from error
    except requests.exceptions.Timeout as error:
        raise LLMUnavailable("The language model took too long to answer. Try a smaller model "
                             "(set LLM_MODEL=qwen2.5:3b).") from error
    if response.status_code == 404:
        raise LLMUnavailable(f"The model '{model}' is not installed. Run: ollama pull {model}")
    if response.status_code != 200:
        raise LLMUnavailable(f"Ollama returned an error ({response.status_code}): {response.text[:200]}")
    return (response.json().get("message") or {}).get("content", "").strip()


def status(model=None) -> dict:
    """Quick health check used by the sidebar: is Ollama running and is the model pulled?"""
    import requests

    model = model or config.LLM_MODEL
    try:
        tags = requests.get(f"{config.OLLAMA_URL}/api/tags", timeout=3).json().get("models", [])
    except Exception:
        return {"running": False, "model_ready": False, "model": model}
    names = {m.get("name", "") for m in tags}
    return {"running": True, "model_ready": model in names or f"{model}:latest" in names, "model": model}
