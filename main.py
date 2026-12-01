import os
import sqlite3
from typing import Literal
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from openai import OpenAI, APIError
from pydantic import BaseModel

load_dotenv()

app = FastAPI(title="AI Ticket Triage Agent")

client = OpenAI(
    api_key=os.getenv("LLM_API_KEY"),
    base_url=os.getenv("LLM_BASE_URL")
)

DB_FILE = "tickets.db"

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
    sender_name: str
    department: Literal["IT", "Facilities", "Logistics", "Billing"]
    urgency: Literal["Low", "Medium", "High", "Critical"]
    location: str
    action_summary: str

# 3. POST /triage: Analyze email, save to SQLite, and escalate if urgent
@app.post("/triage")
def triage_incoming_email(email: IncomingEmail):
    prompt = f"""
Extract ticket details from the email below and return ONLY raw valid JSON matching this exact structure (no markdown, no backticks):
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

        escalated = ticket.urgency in ["High", "Critical"]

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
                    escalated,
                ),
            )
            new_id = cursor.lastrowid

        return {
            "status": "processed",
            "ticket_id": f"TCK-{new_id}",
            "urgent_alert_sent": escalated,
            "extracted_data": ticket
        }
    except APIError as e:
        raise HTTPException(status_code=e.status_code or 500, detail=e.response.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# 4. GET /tickets: Retrieve all stored tickets from the SQLite database
@app.get("/tickets")
def get_all_tickets():
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM tickets ORDER BY id DESC").fetchall()
        return {"total_tickets": len(rows), "tickets": [dict(row) for row in rows]}
