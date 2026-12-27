"""Small client for the local LLM served by Ollama (http://127.0.0.1:11434), standard library only.

Every answer is asked as JSON that follows a given schema, at temperature 0, so that it can be checked
by code before anything is used. Errors are turned into LLMError with a message saying what to do.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

OLLAMA_URL = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
if not OLLAMA_URL.startswith("http"):
    OLLAMA_URL = "http://" + OLLAMA_URL
DEFAULT_MODEL = "qwen3:4b"


class LLMError(RuntimeError):
    pass


def _post(path: str, body: dict, timeout: float) -> dict:
    req = urllib.request.Request(OLLAMA_URL + path, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def check_server(model: str = DEFAULT_MODEL) -> None:
    """Raise LLMError if Ollama is not running or the model is not downloaded."""
    try:
        with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=5) as r:
            tags = json.loads(r.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise LLMError(f"Ollama ne répond pas sur {OLLAMA_URL} ({e}). Ouvre l'application Ollama "
                       f"ou lance `ollama serve` dans un autre terminal.") from e
    names = {m["name"] for m in tags.get("models", [])}
    if model not in names and f"{model}:latest" not in names:
        raise LLMError(f"Le modèle {model} n'est pas téléchargé. Lance : ollama pull {model}")


def chat_json(system: str, user: str, schema: dict, model: str = DEFAULT_MODEL,
              timeout: float = 180, retries: int = 2) -> tuple[dict, dict]:
    """Ask once (plus `retries` if the call fails or the answer is not valid JSON).

    Returns (parsed answer, info) where info has seconds, tokens and the number of attempts."""
    body = {"model": model, "stream": False, "format": schema, "think": False,
            "options": {"temperature": 0, "seed": 0, "num_ctx": 8192},  # room for a whole glossary
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    last = None
    for attempt in range(1, retries + 2):
        t0 = time.perf_counter()
        try:
            resp = _post("/api/chat", body, timeout)
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")
            if "think" in detail and "think" in body:  # model or Ollama version without the option
                body.pop("think")
                last = LLMError(detail)
                continue
            last = LLMError(f"Ollama a refusé la demande ({e.code}) : {detail}")
            continue
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = LLMError(f"Pas de réponse d'Ollama ({e})")
            continue
        content = resp.get("message", {}).get("content", "")
        info = {"seconds": round(time.perf_counter() - t0, 2), "attempts": attempt,
                "prompt_tokens": resp.get("prompt_eval_count"), "answer_tokens": resp.get("eval_count")}
        try:
            return json.loads(content), info
        except json.JSONDecodeError:
            last = LLMError(f"Réponse qui n'est pas du JSON : {content[:200]!r}")
    raise last
