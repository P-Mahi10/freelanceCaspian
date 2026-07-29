"""LLM drafting wrapper for Relay."""

from __future__ import annotations

from dataclasses import dataclass
import json
import logging
import re
from typing import Any

from google import genai

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DraftReply:
    draft: str
    confidence: float
    reason: str


class RelayLLM:
    """Generate draft replies for owner approval.

    The model is asked for strict JSON output, but parsing is defensive so an
    imperfect model response cannot crash message handling.
    """

    def __init__(self, model: str = "gemini-2.5-flash", client: Any | None = None) -> None:
        self._model = model
        self._client = client or genai.Client()

    def draft_reply(self, client_history: list[dict[str, Any]], new_message: str) -> DraftReply:
        prompt = self._build_prompt(client_history, new_message)
        try:
            response = self._client.models.generate_content(
                model=self._model,
                contents=prompt,
            )
            raw_text = (getattr(response, "text", "") or "").strip()
        except Exception as exc:
            logger.exception("Gemini draft generation failed")
            return DraftReply(
                draft="I am unable to draft a response right now.",
                confidence=0.0,
                reason=f"LLM call failed: {exc}",
            )

        parsed = self._parse_response(raw_text)
        if parsed is None:
            fallback_text = raw_text if raw_text else "I am unable to draft a response right now."
            return DraftReply(draft=fallback_text, confidence=0.0, reason="Malformed model JSON output")
        return parsed

    def _build_prompt(self, client_history: list[dict[str, Any]], new_message: str) -> str:
        history_lines: list[str] = []
        for item in client_history:
            direction = str(item.get("direction", "")).strip()
            text = str(item.get("text", "")).strip()
            history_lines.append(f"{direction}: {text}")

        history_block = "\n".join(history_lines) if history_lines else "(no prior history)"

        return (
            "You are drafting a concise professional client reply for a human operator.\n"
            "Return ONLY a JSON object with exactly these keys:\n"
            "draft (string), confidence (number between 0 and 1), reason (string).\n"
            "No markdown, no code fences, no extra text.\n\n"
            f"Client history:\n{history_block}\n\n"
            f"New client message:\n{new_message}\n"
        )

    def _parse_response(self, raw_text: str) -> DraftReply | None:
        if not raw_text:
            return None

        cleaned = self._strip_code_fences(raw_text)
        json_payload = self._extract_json_object(cleaned)
        if json_payload is None:
            return None

        try:
            obj = json.loads(json_payload)
        except json.JSONDecodeError:
            return None

        if not isinstance(obj, dict):
            return None

        draft = str(obj.get("draft", "")).strip()
        reason = str(obj.get("reason", "")).strip()

        confidence_raw = obj.get("confidence", 0.0)
        try:
            confidence = float(confidence_raw)
        except (TypeError, ValueError):
            confidence = 0.0

        confidence = max(0.0, min(1.0, confidence))

        if not draft:
            draft = "I am unable to draft a response right now."
        if not reason:
            reason = "No reason provided"

        return DraftReply(draft=draft, confidence=confidence, reason=reason)

    @staticmethod
    def _strip_code_fences(text: str) -> str:
        stripped = text.strip()
        if stripped.startswith("```"):
            stripped = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", stripped)
            stripped = re.sub(r"\s*```$", "", stripped)
        return stripped.strip()

    @staticmethod
    def _extract_json_object(text: str) -> str | None:
        start = text.find("{")
        if start == -1:
            return None

        depth = 0
        for idx in range(start, len(text)):
            char = text[idx]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    return text[start : idx + 1]

        return None
