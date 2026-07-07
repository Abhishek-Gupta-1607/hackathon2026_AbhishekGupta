from __future__ import annotations

import requests
import streamlit as st

st.set_page_config(page_title="AI Support Agent", layout="wide")
st.title("AI Support Resolution Agent")

st.caption("Submit a ticket and inspect autonomous reasoning + tool chain.")

with st.form("ticket_form"):
    ticket_text = st.text_area("Support query", placeholder="I want a refund for order ORD-1001")
    ticket_id = st.text_input("Ticket ID", value="UI-001")
    customer_email = st.text_input("Customer Email", value="a@example.com")
    order_id = st.text_input("Order ID", value="ORD-1001")
    product_id = st.text_input("Product ID", value="PROD-10")
    submitted = st.form_submit_button("Process Ticket")

if submitted:
    payload = {
        "id": ticket_id,
        "text": ticket_text,
        "customer_email": customer_email,
        "order_id": order_id or None,
        "product_id": product_id or None,
    }
    try:
        res = requests.post("http://localhost:8000/process_ticket", json=payload, timeout=40)
        res.raise_for_status()
        data = res.json()

        st.subheader("Final Decision")
        st.write(f"Action: `{data['final_action']}`")
        st.write(f"Confidence: `{data['confidence']}`")
        st.write(f"Escalated: `{data['escalated']}`")
        if data.get("final_message"):
            st.info(data["final_message"])

        st.subheader("Reasoning Summary")
        st.code(data.get("reasoning_summary", ""))

        st.subheader("Tool Calls")
        for call in data.get("tool_calls", []):
            status = "✅" if call.get("status") == "ok" else "❌"
            st.write(f"{status} {call.get('name')} (attempt={call.get('attempt')}, latency={call.get('latency_ms')}ms)")
            if call.get("error"):
                st.caption(f"error: {call['error']}")

    except Exception as exc:  # noqa: BLE001
        st.error(f"Request failed: {exc}")
