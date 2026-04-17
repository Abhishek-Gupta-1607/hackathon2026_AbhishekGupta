from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

from src.models import Category, Priority, Ticket


class LLMError(Exception):
    pass


class OpenAICompatibleLLM:
    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        timeout_sec: int = 20,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_sec = timeout_sec

    @staticmethod
    def from_env() -> "OpenAICompatibleLLM | None":
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            return None
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
        base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip() or "https://api.openai.com/v1"
        return OpenAICompatibleLLM(api_key=api_key, model=model, base_url=base_url)

    def _chat(self, messages: list[dict[str, str]], temperature: float = 0.1) -> str:
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }
        req = urllib.request.Request(
            url=f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                body = resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise LLMError(f"HTTP {exc.code}: {detail[:400]}") from exc
        except Exception as exc:  # noqa: BLE001
            raise LLMError(str(exc)) from exc

        try:
            data = json.loads(body)
            return data["choices"][0]["message"]["content"]
        except Exception as exc:  # noqa: BLE001
            raise LLMError(f"Malformed LLM response: {body[:300]}") from exc

    async def classify_ticket(self, ticket: Ticket) -> dict[str, Any]:
        import asyncio

        prompt = (
            "Classify this support ticket. Return strict JSON with keys: "
            "category(one of: refund, shipping, warranty, order_status, unknown), "
            "priority(one of: low, medium, high), "
            "confidence(0..1), "
            "reason(one sentence)."
        )
        user = {
            "ticket_id": ticket.ticket_id,
            "customer_email": ticket.customer_email,
            "order_id": ticket.order_id,
            "product_id": ticket.product_id,
            "message": ticket.message,
        }
        content = await asyncio.to_thread(
            self._chat,
            [
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(user)},
            ],
            0.0,
        )
        data = json.loads(content)

        category = str(data.get("category", "unknown"))
        priority = str(data.get("priority", "medium"))
        confidence = float(data.get("confidence", 0.6))
        reason = str(data.get("reason", "llm classification"))

        if category not in {c.value for c in Category}:
            category = Category.UNKNOWN.value
        if priority not in {p.value for p in Priority}:
            priority = Priority.MEDIUM.value
        confidence = max(0.0, min(1.0, round(confidence, 2)))

        return {
            "category": category,
            "priority": priority,
            "confidence": confidence,
            "reason": reason,
        }

    async def draft_reply(self, ticket: Ticket, context: dict[str, Any]) -> dict[str, Any]:
        import asyncio

        prompt = (
            "Draft a concise customer support reply in <=70 words. "
            "Return strict JSON with keys: message, tone. "
            "Message must be professional and actionable."
        )
        user = {
            "ticket": {
                "ticket_id": ticket.ticket_id,
                "message": ticket.message,
                "order_id": ticket.order_id,
                "product_id": ticket.product_id,
            },
            "context": context,
        }
        content = await asyncio.to_thread(
            self._chat,
            [
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(user)},
            ],
            0.2,
        )
        data = json.loads(content)
        message = str(data.get("message", "Thanks for contacting support. We are reviewing your request."))
        tone = str(data.get("tone", "professional"))
        return {"message": message, "tone": tone}
