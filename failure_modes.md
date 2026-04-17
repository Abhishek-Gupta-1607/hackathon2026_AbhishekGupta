# Failure Mode Analysis

## 1) Tool timeout while fetching customer/order
- **Failure**: `get_customer` or `get_order` can timeout.
- **Handling**: Agent retries with bounded backoff (`retry_budget=2`).
- **Fallback**: If retries are exhausted, the ticket is escalated with failure summary (`escalated_on_failure`) instead of dropping/crashing.

## 2) Malformed tool output from refund eligibility service
- **Failure**: `check_refund_eligibility` may return malformed payload.
- **Handling**: Response is schema-validated with Pydantic (`RefundEligibility`).
- **Fallback**: Invalid payload is treated as non-eligible and escalated with explicit reason (`malformed_eligibility_response`).

## 3) Irreversible action risk (issuing incorrect refund)
- **Failure**: Calling `issue_refund` without eligibility check is dangerous.
- **Handling**: Agent logic enforces strict sequence: `get_order` -> `check_refund_eligibility` -> `issue_refund`.
- **Fallback**: If eligibility is false/unknown, no refund is issued; case is escalated.

## 4) Partial processing under concurrency
- **Failure**: One ticket crashes while others process.
- **Handling**: Ticket-level isolation via async task per ticket and per-ticket try/except.
- **Fallback**: Individual failed tickets are escalated and still produce audit records.
