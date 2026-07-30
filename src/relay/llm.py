"""Gemini-powered reply drafting for Relay."""

from __future__ import annotations

from dataclasses import dataclass
import logging
import time
from typing import Any, Callable

from google import genai

from .profile import Profile

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DraftReply:
    """A generated reply, or an explanation of why generation failed."""

    draft: str
    error: str | None = None


class RelayLLM:
    """Generate one plain-text draft for automatic client delivery."""

    def __init__(
        self,
        model: str = "gemini-2.5-flash",
        client: Any | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        max_retries: int = 3,
    ) -> None:
        self._model = model
        self._client = client or genai.Client()
        self._sleep_fn = sleep_fn
        self._max_retries = max_retries

    def draft_reply(self, client_history: list[dict[str, Any]], new_message: str, profile: Profile) -> DraftReply:
        prompt = self._build_prompt(client_history, new_message, profile)
        last_error: Exception | None = None

        for attempt in range(self._max_retries + 1):
            try:
                response = self._client.models.generate_content(model=self._model, contents=prompt)
                draft = (getattr(response, "text", "") or "").strip()
                if draft:
                    return DraftReply(draft=draft)
                return DraftReply(draft="Draft unavailable: Gemini returned an empty response.", error="empty_response")
            except Exception as exc:
                last_error = exc
                if attempt < self._max_retries and self._is_retryable_exception(exc):
                    self._sleep_fn(0.5 * (2**attempt))
                    continue
                logger.exception("Gemini draft generation failed")
                break

        explanation = f"Draft unavailable: Gemini failed ({last_error})." if last_error else "Draft unavailable: Gemini failed."
        return DraftReply(draft=explanation, error=str(last_error) if last_error else "gemini_unavailable")

    @staticmethod
    def _build_prompt(client_history: list[dict[str, Any]], new_message: str, profile: Profile) -> str:
        history = "\n".join(
            f"{item.get('direction', '')}: {str(item.get('text', '')).strip()}" for item in client_history
        ) or "(no prior history)"
        return (
            "You are replying on behalf of the following freelancer.\n\n"
            f"Business:\n{profile.business}\n\n"
            f"Services:\n{profile.services}\n\n"
            f"Tone:\n{profile.tone}\n\n"
            f"Portfolio:\n{profile.portfolio}\n\n"
            "Reply professionally. Do not invent pricing. Do not promise deadlines. "
            "Be consistent with the owner's profile.\n"
            "Return only the reply text; no JSON, labels, analysis, or markdown.\n\n"
            f"Conversation history:\n{history}\n\nActual client message:\n{new_message}"
        )

    @staticmethod
    def _is_retryable_exception(exc: Exception) -> bool:
        message = f"{type(exc).__name__}: {exc}".lower()
        if any(token in message for token in ("invalid api key", "unauthorized", "permission denied", "forbidden", "bad request")):
            return False
        return any(token in message for token in ("503", "timeout", "temporarily unavailable", "429", "quota", "rate limit", "connection"))
