from __future__ import annotations

import asyncio
import random
from datetime import datetime, timedelta

random.seed(42)

ORDERS = {
    "ORD-1001": {"status": "delivered", "delivered_days_ago": 3, "amount": 1499.0},
    "ORD-1002": {"status": "in_transit", "delivered_days_ago": None, "amount": 899.0},
    "ORD-1003": {"status": "delivered", "delivered_days_ago": 18, "amount": 299.0},
    "ORD-1004": {"status": "cancelled", "delivered_days_ago": None, "amount": 499.0},
    "ORD-1005": {"status": "delivered", "delivered_days_ago": 1, "amount": 1999.0},
}

CUSTOMERS = {
    "a@example.com": {"tier": "gold", "orders": 12},
    "b@example.com": {"tier": "silver", "orders": 4},
    "c@example.com": {"tier": "bronze", "orders": 1},
    "d@example.com": {"tier": "gold", "orders": 23},
}

PRODUCTS = {
    "PROD-10": {"name": "Noise Cancelling Headphones", "category": "electronics", "warranty_months": 12},
    "PROD-11": {"name": "Fitness Band", "category": "wearables", "warranty_months": 6},
    "PROD-12": {"name": "Coffee Maker", "category": "appliances", "warranty_months": 24},
}

KB = {
    "refund": "Refunds are eligible within 7 days of delivery if item is undamaged.",
    "shipping": "In-transit orders can be tracked; delays over 5 business days may be compensated.",
    "warranty": "Warranty claims require product id and issue details; replacement approval is manual if uncertain.",
}


class ToolError(Exception):
    pass


async def _simulate_latency() -> None:
    await asyncio.sleep(random.uniform(0.02, 0.2))


async def get_order(order_id: str) -> dict:
    await _simulate_latency()
    if random.random() < 0.05:
        raise asyncio.TimeoutError("get_order timeout")
    if order_id not in ORDERS:
        raise ToolError("order not found")
    return {"order_id": order_id, **ORDERS[order_id], "timestamp": datetime.utcnow().isoformat()}


async def check_refund_eligibility(order_id: str) -> dict:
    await _simulate_latency()
    if random.random() < 0.1:
        return {"bad": "malformed"}
    order = ORDERS.get(order_id)
    if not order:
        raise ToolError("order not found")
    if order["status"] != "delivered":
        return {"eligible": False, "reason": f"status={order['status']}"}
    eligible = (order["delivered_days_ago"] or 999) <= 7
    reason = "within_refund_window" if eligible else "past_refund_window"
    return {"eligible": eligible, "reason": reason}


async def get_customer(email: str) -> dict:
    await _simulate_latency()
    if random.random() < 0.08:
        raise asyncio.TimeoutError("get_customer timeout")
    profile = CUSTOMERS.get(email, {"tier": "bronze", "orders": 0})
    return {"email": email, **profile}


async def get_product(product_id: str) -> dict:
    await _simulate_latency()
    if product_id not in PRODUCTS:
        raise ToolError("product not found")
    return {"product_id": product_id, **PRODUCTS[product_id]}


async def search_knowledge_base(query: str) -> dict:
    await _simulate_latency()
    q = query.lower()
    if "refund" in q:
        return {"snippet": KB["refund"]}
    if "ship" in q or "track" in q:
        return {"snippet": KB["shipping"]}
    if "warranty" in q or "replace" in q:
        return {"snippet": KB["warranty"]}
    return {"snippet": "No exact match; escalate if confidence is low."}


async def issue_refund(order_id: str, amount: float) -> dict:
    await _simulate_latency()
    if random.random() < 0.03:
        raise ToolError("refund gateway unavailable")
    return {"ok": True, "refund_id": f"RF-{order_id}", "amount": amount}


async def send_reply(ticket_id: str, message: str) -> dict:
    await _simulate_latency()
    return {"ok": True, "ticket_id": ticket_id, "message_length": len(message)}


async def escalate(ticket_id: str, summary: str, priority: str) -> dict:
    await _simulate_latency()
    return {"ok": True, "ticket_id": ticket_id, "priority": priority, "summary": summary[:180]}
