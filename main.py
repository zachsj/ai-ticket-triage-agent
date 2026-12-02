import json
import os
import secrets
import sqlite3
import urllib.request
from typing import Literal
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException
from openai import APIError, OpenAI
from pydantic import BaseModel

load_dotenv()

app = FastAPI(title="AI Ticket Triage Agent")

client = OpenAI(
    api_key=os.getenv("LLM_API_KEY"),
    base_url=os.getenv("LLM_BASE_URL")
)

DB_FILE = "tickets.db"

# Security Guardrail: Require matching X-Webhook-Secret header on all routes
def verify_secret(x_webhook_secret: str = Header(default="")):
    expected = os.getenv("WEBHOOK_SECRET", "")
    if not expected or not secrets.compare_digest(x_webhook_secret, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing webhook secret")

# Slack Notification Helper (Zero external dependencies)
def send_slack_alert(ticket_id: int, sender_email: str, ticket: "TicketExtraction") -> bool:
    webhook_url = os.getenv("SLACK_WEBHOOK_URL", "").strip()
    if not webhook_url:
        print("Warning: SLACK_WEBHOOK_URL not set in .env; skipping Slack alert.")
        return False

    emoji = "🚨" if ticket.urgency == "Critical" else "⚠️"
    payload = {
        "text": (
            f"{emoji} *URGENT TICKET ALERT (`TCK-{ticket_id}`)*\n"
            f"*Urgency:* {ticket.urgency} | *Department:* {ticket.department}\n"
            f"*From:* {ticket.sender_name} ({sender_email})\n"
            f"*Location:* {ticket.location}\n"
            f"*Summary:* {ticket.action_summary}"
        )
    }

    req = urllib.request.Request(
        webhook_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status == 200
    except Exception as e:
        print(f"Failed to send Slack alert: {e}")
        return False

# 1. Initialize SQLite database and create the tickets table on startup
def init_db():
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_email TEXT,
                sender_name TEXT,
                department TEXT,
                urgency TEXT,
                location TEXT,
                action_summary TEXT,
                urgent_alert_sent BOOLEAN,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

init_db()

# 2. Input & Output Schemas (Pydantic Guardrails)
class IncomingEmail(BaseModel):
    sender_email: str
    body: str

class TicketExtraction(BaseModel):
    sender_name: str = "Unknown"
    department: Literal["IT", "Facilities", "Logistics", "Billing"] = "IT"
    urgency: Literal["Low", "Medium", "High", "Critical"] = "Low"
    location: str = "Unknown"
    action_summary: str = "No summary provided"

# 3. POST /triage: Analyze email, save to SQLite, and escalate if urgent
@app.post("/triage", dependencies=[Depends(verify_secret)])
def triage_incoming_email(email: IncomingEmail):
    prompt = f"""
Extract ticket details from the email below and return ONLY raw valid JSON matching this exact structure (no markdown, no backticks).
Use "Unknown" if sender_name or location is not mentioned:
{{
  "sender_name": "string",
  "department": "IT | Facilities | Logistics | Billing",
  "urgency": "Low | Medium | High | Critical",
  "location": "string",
  "action_summary": "one short sentence"
}}

Email:
{email.body}
"""

    try:
        response = client.chat.completions.create(
            model=os.getenv("LLM_MODEL"),
            messages=[{"role": "user", "content": prompt}]
        )
        raw_json = response.choices[0].message.content.strip()
        raw_json = raw_json.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        ticket = TicketExtraction.model_validate_json(raw_json)

        is_urgent = ticket.urgency in ["High", "Critical"]

        # Save the validated ticket permanently into SQLite
        with sqlite3.connect(DB_FILE) as conn:
            cursor = conn.execute(
                """
                INSERT INTO tickets (
                    sender_email, sender_name, department, urgency, location, action_summary, urgent_alert_sent
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    email.sender_email,
                    ticket.sender_name,
                    ticket.department,
                    ticket.urgency,
                    ticket.location,
                    ticket.action_summary,
                    False,
                ),
            )
            new_id = cursor.lastrowid

        # Send real Slack alert if urgency is High or Critical
        alert_sent = False
        if is_urgent:
            alert_sent = send_slack_alert(new_id, email.sender_email, ticket)
            if alert_sent:
                with sqlite3.connect(DB_FILE) as conn:
                    conn.execute(
                        "UPDATE tickets SET urgent_alert_sent = ? WHERE id = ?",
                        (True, new_id),
                    )

        return {
            "status": "processed",
            "ticket_id": f"TCK-{new_id}",
            "urgent_alert_sent": alert_sent,
            "extracted_data": ticket
        }
    except APIError as e:
        raise HTTPException(status_code=e.status_code or 500, detail=e.response.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# 4. GET /tickets: Retrieve all stored tickets from the SQLite database
@app.get("/tickets", dependencies=[Depends(verify_secret)])
def get_all_tickets():
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM tickets ORDER BY id DESC").fetchall()
        return {"total_tickets": len(rows), "tickets": [dict(row) for row in rows]}
