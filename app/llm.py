"""Single local Ollama client for chat and embedding calls."""

from __future__ import annotations

import json
import time
from collections.abc import Mapping, Sequence
from typing import Any

import ollama

from app.config import EMBED_MODEL, OLLAMA_HOST, OLLAMA_MODEL

_CLIENT = ollama.Client(host=OLLAMA_HOST, timeout=120)


class LocalModelError(RuntimeError):
    """Raised when the local Ollama service cannot complete a request."""

    def __init__(self, message: str, *, reason: str = "unavailable") -> None:
        super().__init__(message)
        self.reason = reason


def chat(
    messages: Sequence[Mapping[str, str]],
    *,
    temperature: float = 0.2,
    json_mode: bool = False,
    think: bool = False,
    timeout: int = 120,
    num_predict: int | None = None,
    keep_alive: int | str | None = None,
) -> str | dict[str, Any] | list[Any]:
    """Call the configured local chat model, defensively parsing JSON output."""
    if not messages:
        raise ValueError("At least one chat message is required.")
    if not 0 <= temperature <= 0.3:
        raise ValueError("Project chat temperature must be between 0 and 0.3.")
    if timeout < 1:
        raise ValueError("Timeout must be a positive number of seconds.")
    if num_predict is not None and not 1 <= num_predict <= 4096:
        raise ValueError("num_predict must be between 1 and 4096 when provided.")

    started = time.perf_counter()
    request_messages = [dict(message) for message in messages]
    options = {"temperature": temperature, "num_ctx": 4096}
    if num_predict is not None:
        options["num_predict"] = num_predict
    client = _CLIENT if timeout == 120 else ollama.Client(host=OLLAMA_HOST, timeout=timeout)
    close_client = timeout != 120
    for attempt in range(2 if json_mode else 1):
        try:
            chat_request = {
                "model": OLLAMA_MODEL,
                "messages": request_messages,
                "format": "json" if json_mode else None,
                "think": think,
                "options": options,
            }
            if keep_alive is not None:
                chat_request["keep_alive"] = keep_alive
            response = client.chat(**chat_request)
            content = response.message.content
            if not json_mode:
                print(f"Ollama chat completed in {time.perf_counter() - started:.2f}s")
                if close_client:
                    client.close()
                return content
            try:
                parsed = json.loads(content)
                if isinstance(parsed, (dict, list)):
                    print(f"Ollama JSON chat completed in {time.perf_counter() - started:.2f}s")
                    if close_client:
                        client.close()
                    return parsed
            except json.JSONDecodeError:
                pass
            request_messages.extend(
                [
                    {"role": "assistant", "content": content},
                    {"role": "user", "content": "Return only one valid JSON object or array, without Markdown."},
                ]
            )
        except Exception as exc:
            print(f"Ollama chat failed ({type(exc).__name__})")
            if attempt == (1 if json_mode else 0):
                if close_client:
                    client.close()
                reason = "timeout" if "timeout" in type(exc).__name__.casefold() else "unavailable"
                raise LocalModelError(
                    "The local Ollama model is unavailable. Check that Ollama is running and the configured model is installed.",
                    reason=reason,
                ) from None

    if close_client:
        client.close()
    print(f"Ollama JSON chat returned invalid JSON after retry ({time.perf_counter() - started:.2f}s)")
    return {"error": "The local model did not return valid JSON."}


def embed(texts: Sequence[str]) -> list[list[float]]:
    """Return local bge-m3 embeddings in the same order as the input texts."""
    if not texts:
        return []
    started = time.perf_counter()
    try:
        response = _CLIENT.embed(model=EMBED_MODEL, input=list(texts))
    except Exception as exc:
        print(f"Ollama embedding failed ({type(exc).__name__})")
        raise LocalModelError(
            f"The local embedding model {EMBED_MODEL!r} is unavailable."
        ) from None
    embeddings = response.get("embeddings")
    if not embeddings or len(embeddings) != len(texts):
        raise LocalModelError("Ollama returned an unexpected embedding result.")
    print(f"Ollama embedded {len(texts)} texts in {time.perf_counter() - started:.2f}s")
    return embeddings
