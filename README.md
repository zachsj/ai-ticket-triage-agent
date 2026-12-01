# Autonomous AI Ticket Triage Agent

An event-driven AI microservice built with **Python**, **FastAPI**, **Pydantic**, **SQLite**, and the **OpenAI SDK** (configured for vendor-agnostic LLM routing across Google Gemini, OpenAI, and Anthropic).

## Architecture & Workflow
1. **Webhook Ingestion (`POST /triage`):** Receives unstructured incoming messages via REST API.
2. **Context-Aware LLM Reasoning:** Evaluates operational impact, extracts sender/location details, and assigns urgency without brittle keyword rules.
3. **Pydantic Guardrails:** Enforces strict JSON schema validation and `Literal` enum constraints (`department`, `urgency`) before database storage.
4. **SQLite Persistence & Escalation:** Saves validated ticket records with auto-incrementing IDs into SQLite and triggers urgent escalation flags for `High` and `Critical` incidents.
5. **Audit Endpoint (`GET /tickets`):** Exposes a REST endpoint to query and retrieve stored ticket history.

## Quick Setup
1. Clone the repository and create a virtual environment:
   ```bash
   python -m venv venv
   source venv/Scripts/activate  # Windows Git Bash
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and add your API key:
   ```bash
   cp .env.example .env
   ```
3. Start the FastAPI server:
   ```bash
   uvicorn main:app --reload
   ```
4. Open `http://localhost:8000/docs` to test `POST /triage` and `GET /tickets` via Swagger UI.
