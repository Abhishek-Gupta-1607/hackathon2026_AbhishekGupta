from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from src.agent import Agent
from src.llm_client import OpenAICompatibleLLM
from src.models import Ticket

app = FastAPI(title="Autonomous Support Resolution Agent", version="1.0.0")


class TicketRequest(BaseModel):
    id: str
    text: str
    customer_email: str = "a@example.com"
    order_id: str | None = "ORD-1001"
    product_id: str | None = "PROD-10"


class BatchTicketRequest(BaseModel):
    tickets: list[TicketRequest]


def _build_agent() -> Agent:
    llm = OpenAICompatibleLLM.from_env()
    return Agent(concurrency=5, llm=llm, enable_llm=True)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/process_ticket")
async def process_ticket(ticket: TicketRequest) -> dict[str, Any]:
    try:
        agent = _build_agent()
        payload = Ticket(
            ticket_id=ticket.id,
            customer_email=ticket.customer_email,
            order_id=ticket.order_id,
            product_id=ticket.product_id,
            message=ticket.text,
            created_at="2026-04-17T00:00:00Z",
        )
        audits = await agent.run([payload])
        return audits[0].to_dict()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/process_tickets")
async def process_tickets(batch: BatchTicketRequest) -> dict[str, Any]:
    try:
        agent = _build_agent()
        payload = [
            Ticket(
                ticket_id=t.id,
                customer_email=t.customer_email,
                order_id=t.order_id,
                product_id=t.product_id,
                message=t.text,
                created_at="2026-04-17T00:00:00Z",
            )
            for t in batch.tickets
        ]
        audits = await agent.run(payload)
        return {
            "count": len(audits),
            "audits": [a.to_dict() for a in audits],
            "dead_letter": agent.dead_letter_items(audits),
        }
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc
