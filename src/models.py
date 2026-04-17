from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class Category(str, Enum):
    ORDER_STATUS = "order_status"
    REFUND = "refund"
    WARRANTY = "warranty"
    SHIPPING = "shipping"
    UNKNOWN = "unknown"


class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass
class Ticket:
    ticket_id: str
    customer_email: str
    message: str
    created_at: str
    order_id: str | None = None
    product_id: str | None = None

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "Ticket":
        return Ticket(
            ticket_id=str(data["ticket_id"]),
            customer_email=str(data["customer_email"]),
            message=str(data["message"]),
            created_at=str(data["created_at"]),
            order_id=data.get("order_id"),
            product_id=data.get("product_id"),
        )


@dataclass
class ToolCallRecord:
    name: str
    status: str
    attempt: int
    started_at: str
    ended_at: str
    latency_ms: int
    input: dict[str, Any]
    output: dict[str, Any] | None = None
    error: str | None = None


@dataclass
class TicketAudit:
    ticket_id: str
    category: Category
    priority: Priority
    confidence: float
    resolvable: bool
    reasoning_summary: str
    final_action: str
    final_message: str | None = None
    escalated: bool = False
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["category"] = self.category.value
        d["priority"] = self.priority.value
        return d
