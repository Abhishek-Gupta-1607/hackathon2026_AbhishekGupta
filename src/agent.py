from __future__ import annotations

import asyncio
import json
import time
from datetime import datetime
from typing import Any, Awaitable, Callable

from src import mock_tools
from src.llm_client import OpenAICompatibleLLM
from src.models import Category, Priority, Ticket, TicketAudit, ToolCallRecord


class Agent:
    def __init__(
        self,
        concurrency: int = 5,
        retry_budget: int = 2,
        llm: OpenAICompatibleLLM | None = None,
        enable_llm: bool = True,
    ) -> None:
        self.semaphore = asyncio.Semaphore(concurrency)
        self.retry_budget = retry_budget
        self.llm = llm
        self.enable_llm = enable_llm
        
        # Load the ML model
        import joblib
        try:
            self.ml_model = joblib.load("intent_classifier.pkl")
            print("Loaded ML intent classifier successfully.")
        except Exception as e:
            print(f"Could not load ML model: {e}")
            self.ml_model = None

    async def _call_tool(
        self,
        audit: TicketAudit,
        name: str,
        fn: Callable[..., Awaitable[dict[str, Any]]],
        **kwargs: Any,
    ) -> dict[str, Any]:
        last_err: Exception | None = None
        for attempt in range(1, self.retry_budget + 2):
            started = time.time()
            start_iso = datetime.utcnow().isoformat()
            try:
                result = await fn(**kwargs)
                audit.tool_calls.append(
                    ToolCallRecord(
                        name=name,
                        status="ok",
                        attempt=attempt,
                        started_at=start_iso,
                        ended_at=datetime.utcnow().isoformat(),
                        latency_ms=int((time.time() - started) * 1000),
                        input=kwargs,
                        output=result,
                    )
                )
                return result
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                audit.tool_calls.append(
                    ToolCallRecord(
                        name=name,
                        status="error",
                        attempt=attempt,
                        started_at=start_iso,
                        ended_at=datetime.utcnow().isoformat(),
                        latency_ms=int((time.time() - started) * 1000),
                        input=kwargs,
                        error=str(exc),
                    )
                )
                if attempt <= self.retry_budget:
                    await asyncio.sleep(0.15 * attempt)
        raise RuntimeError(f"{name} failed after retries: {last_err}")

    def _triage(self, ticket: Ticket) -> tuple[Category, Priority]:
        # If the ML model is loaded, use it for intelligent triage!
        if getattr(self, "ml_model", None) is not None:
            try:
                predicted_intent = self.ml_model.predict([ticket.message])[0]
                
                # Map Bitext intents to Agent Categories
                refund_intents = {"cancel_order", "get_refund", "track_refund", "check_refund_policy", "check_cancellation_fee"}
                shipping_intents = {"track_order", "delivery_options", "delivery_period", "change_shipping_address", "set_up_shipping_address"}
                warranty_intents = {"complaint", "review"} # Using complaint as proxy for warranty/replacement cases
                
                if predicted_intent in refund_intents:
                    return Category.REFUND, Priority.HIGH
                elif predicted_intent in shipping_intents:
                    return Category.SHIPPING, Priority.MEDIUM
                elif predicted_intent in warranty_intents:
                    return Category.WARRANTY, Priority.MEDIUM
                else:
                    return Category.ORDER_STATUS, Priority.LOW
            except Exception as e:
                print(f"ML triage failed, falling back to keywords: {e}")
                
        # Fallback keyword logic
        text = ticket.message.lower()
        if "refund" in text or "money back" in text:
            return Category.REFUND, Priority.HIGH
        if "where" in text or "track" in text or "shipping" in text:
            return Category.SHIPPING, Priority.MEDIUM
        if "broken" in text or "warranty" in text or "replace" in text:
            return Category.WARRANTY, Priority.MEDIUM
        if "status" in text or "delivered" in text or "order" in text:
            return Category.ORDER_STATUS, Priority.LOW
        return Category.UNKNOWN, Priority.MEDIUM

    async def _triage_with_llm(self, audit: TicketAudit, ticket: Ticket) -> tuple[Category, Priority, float]:
        if not self.enable_llm or self.llm is None:
            category, priority = self._triage(ticket)
            return category, priority, 0.0
        result = await self._call_tool(audit, "llm_classify_ticket", self.llm.classify_ticket, ticket=ticket)
        category = Category(result.get("category", Category.UNKNOWN.value))
        priority = Priority(result.get("priority", Priority.MEDIUM.value))
        confidence = float(result.get("confidence", 0.6))
        return category, priority, confidence

    def _confidence(self, category: Category, ticket: Ticket, tool_success_rate: float) -> float:
        base = 0.6 if category == Category.UNKNOWN else 0.8
        if len(ticket.message) < 20:
            base -= 0.1
        return max(0.0, min(1.0, round(base * tool_success_rate, 2)))

    def _needs_dead_letter(self, audit: TicketAudit) -> bool:
        # Dead-letter queue keeps tickets that were recovered unsafely or are too uncertain.
        if audit.final_action == "escalated_on_failure":
            return True
        if audit.confidence < 0.55:
            return True
        error_calls = sum(1 for call in audit.tool_calls if call.status == "error")
        return error_calls >= 2

    async def _process_ticket(self, ticket: Ticket) -> TicketAudit:
        async with self.semaphore:
            audit = TicketAudit(
                ticket_id=ticket.ticket_id,
                category=Category.UNKNOWN,
                priority=Priority.MEDIUM,
                confidence=0.0,
                resolvable=False,
                reasoning_summary="",
                final_action="",
            )
            steps: list[str] = []
            calls = 0

            try:
                category, priority, llm_conf = await self._triage_with_llm(audit, ticket)
                audit.category = category
                audit.priority = priority
                if llm_conf > 0:
                    steps.append(f"llm_triage_confidence={llm_conf}")
                    calls += 1

                customer = await self._call_tool(audit, "get_customer", mock_tools.get_customer, email=ticket.customer_email)
                calls += 1
                steps.append(f"customer_tier={customer['tier']}")

                order = None
                if ticket.order_id:
                    order = await self._call_tool(audit, "get_order", mock_tools.get_order, order_id=ticket.order_id)
                    calls += 1

                kb = await self._call_tool(
                    audit,
                    "search_knowledge_base",
                    mock_tools.search_knowledge_base,
                    query=f"{category.value}: {ticket.message}",
                )
                calls += 1

                if category == Category.REFUND and ticket.order_id and order:
                    eligibility = await self._call_tool(
                        audit,
                        "check_refund_eligibility",
                        mock_tools.check_refund_eligibility,
                        order_id=ticket.order_id,
                    )
                    calls += 1

                    # Schema validation using stdlib checks
                    valid_schema = isinstance(eligibility, dict) and "eligible" in eligibility and "reason" in eligibility
                    if not valid_schema:
                        eligibility = {"eligible": False, "reason": "malformed_eligibility_response"}
                        steps.append("eligibility_schema_error=true")

                    if bool(eligibility["eligible"]):
                        refund = await self._call_tool(
                            audit,
                            "issue_refund",
                            mock_tools.issue_refund,
                            order_id=ticket.order_id,
                            amount=float(order["amount"]),
                        )
                        calls += 1
                        reply_msg = f"Refund processed. Refund id: {refund['refund_id']}. Amount will reflect in 3-5 business days."
                        await self._call_tool(audit, "send_reply", mock_tools.send_reply, ticket_id=ticket.ticket_id, message=reply_msg)
                        calls += 1
                        audit.resolvable = True
                        audit.final_action = "refunded_and_replied"
                        audit.final_message = reply_msg
                        steps.append("refund_path=resolved")
                    else:
                        summary = (
                            f"Refund ineligible ({eligibility['reason']}); customer={customer['tier']}; "
                            f"order_status={order['status']}; kb={kb['snippet']}"
                        )
                        await self._call_tool(
                            audit,
                            "escalate",
                            mock_tools.escalate,
                            ticket_id=ticket.ticket_id,
                            summary=summary,
                            priority=Priority.HIGH.value,
                        )
                        calls += 1
                        audit.escalated = True
                        audit.final_action = "escalated_refund_case"
                        steps.append("refund_path=escalated")

                elif category in {Category.SHIPPING, Category.ORDER_STATUS} and order:
                    reply_msg = f"Current order status: {order['status']}. Guidance: {kb['snippet']}"
                    if self.enable_llm and self.llm is not None:
                        drafted = await self._call_tool(
                            audit,
                            "llm_draft_reply",
                            self.llm.draft_reply,
                            ticket=ticket,
                            context={"order": order, "kb": kb, "category": category.value},
                        )
                        calls += 1
                        reply_msg = drafted.get("message", reply_msg)
                    await self._call_tool(audit, "send_reply", mock_tools.send_reply, ticket_id=ticket.ticket_id, message=reply_msg)
                    calls += 1
                    audit.resolvable = True
                    audit.final_action = "status_replied"
                    audit.final_message = reply_msg
                    steps.append("status_path=resolved")

                elif category == Category.WARRANTY and ticket.product_id:
                    product = await self._call_tool(audit, "get_product", mock_tools.get_product, product_id=ticket.product_id)
                    calls += 1
                    reply_msg = (
                        f"Product '{product['name']}' has {product['warranty_months']} months warranty. "
                        f"Next step: issue verification. {kb['snippet']}"
                    )
                    if self.enable_llm and self.llm is not None:
                        drafted = await self._call_tool(
                            audit,
                            "llm_draft_reply",
                            self.llm.draft_reply,
                            ticket=ticket,
                            context={"product": product, "kb": kb, "category": category.value},
                        )
                        calls += 1
                        reply_msg = drafted.get("message", reply_msg)
                    await self._call_tool(audit, "send_reply", mock_tools.send_reply, ticket_id=ticket.ticket_id, message=reply_msg)
                    calls += 1
                    audit.resolvable = True
                    audit.final_action = "warranty_guidance_replied"
                    audit.final_message = reply_msg
                    steps.append("warranty_path=resolved")

                else:
                    summary = f"Insufficient structured context. category={category.value}, message={ticket.message[:140]}"
                    await self._call_tool(
                        audit,
                        "escalate",
                        mock_tools.escalate,
                        ticket_id=ticket.ticket_id,
                        summary=summary,
                        priority=priority.value,
                    )
                    calls += 1
                    audit.escalated = True
                    audit.final_action = "escalated_low_confidence"
                    steps.append("fallback=escalated")

            except Exception as exc:  # noqa: BLE001
                await self._call_tool(
                    audit,
                    "escalate",
                    mock_tools.escalate,
                    ticket_id=ticket.ticket_id,
                    summary=f"Processing failed safely: {exc}",
                    priority=Priority.HIGH.value,
                )
                calls += 1
                audit.escalated = True
                audit.final_action = "escalated_on_failure"
                steps.append("global_exception_recovered")

            success_calls = sum(1 for c in audit.tool_calls if c.status == "ok")
            tool_success_rate = success_calls / max(1, len(audit.tool_calls))
            audit.confidence = self._confidence(category, ticket, tool_success_rate)
            audit.reasoning_summary = "; ".join(steps) if calls >= 3 else "rule_violation_fewer_than_3_tool_calls"
            return audit

    async def run(self, tickets: list[Ticket]) -> list[TicketAudit]:
        return await asyncio.gather(*(self._process_ticket(t) for t in tickets))

    def dead_letter_items(self, audits: list[TicketAudit]) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for audit in audits:
            if not self._needs_dead_letter(audit):
                continue
            items.append(
                {
                    "ticket_id": audit.ticket_id,
                    "final_action": audit.final_action,
                    "confidence": audit.confidence,
                    "error_calls": sum(1 for call in audit.tool_calls if call.status == "error"),
                    "reasoning_summary": audit.reasoning_summary,
                }
            )
        return items


def load_tickets(path: str) -> list[Ticket]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [Ticket.from_dict(item) for item in data]
