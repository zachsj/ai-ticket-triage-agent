import os
from typing import Literal
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from openai import OpenAI, APIError
from pydantic import BaseModel

load_dotenv()

# 1. Initialize the FastAPI web server
app = FastAPI(title="AI Ticket Triage Agent")

client = OpenAI(
    api_key=os.getenv("LLM_API_KEY"),
    base_url=os.getenv("LLM_BASE_URL")
)

# 2. Input schema: What external systems must send TO your server
class IncomingEmail(BaseModel):
    sender_email: str
    body: str

# 3. Output schema: What your AI extracts and returns
class TicketExtraction(BaseModel):
    sender_name: str
    department: Literal["IT", "Facilities", "Logistics", "Billing"]
    urgency: Literal["Low", "Medium", "High", "Critical"]
    location: str
    action_summary: str

# 4. Create a live POST endpoint at http://127.0.0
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

        # Trigger action logic
        ticket_id = "TCK-9042"
        escalated = ticket.urgency in ["High", "Critical"]

        return {
            "status": "processed",
            "ticket_id": ticket_id,
            "urgent_alert_sent": escalated,
            "extracted_data": ticket
        }
    except APIError as e:
        raise HTTPException(status_code=e.status_code or 500, detail=e.response.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
