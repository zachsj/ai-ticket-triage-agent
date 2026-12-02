# Autonomous AI Ticket Triage Agent

An event-driven AI microservice built with **Python**, **FastAPI**, **Pydantic**, **SQLite**, **MCP (Model Context Protocol)**, and the **OpenAI SDK** (configured for vendor-agnostic LLM routing across Google Gemini, OpenAI, and Anthropic).

## Architecture & Workflow
1. **Webhook Authentication & Ingestion (`POST /triage`):** Verifies incoming requests using constant-time header authentication (`X-Webhook-Secret`) and validates raw email payloads via Pydantic.
2. **Context-Aware LLM Reasoning:** Evaluates operational impact, extracts sender/location details, and assigns urgency without brittle keyword rules.
3. **Pydantic Guardrails & Fallbacks:** Enforces strict JSON schema validation, `Literal` enum constraints (`department`, `urgency`), and safe `"Unknown"` defaults for missing fields before database storage.
4. **SQLite Persistence & Escalation:** Saves validated ticket records with auto-incrementing IDs into SQLite and triggers urgent escalation flags for `High` and `Critical` incidents.
5. **Audit Endpoint (`GET /tickets`):** Exposes a protected REST endpoint to query and retrieve stored ticket history.

## MCP Server Integration (`mcp_server.py`)
Includes a standalone **Model Context Protocol (MCP)** server built with `FastMCP` that exposes read-only SQLite ticket tools (`get_recent_tickets`, `get_critical_tickets`) to MCP-compatible AI clients (such as Claude Desktop or Claude Code). Run `python test_mcp.py` to verify tool discovery and live SQLite querying over `stdio`.

## Quick Setup
1. Clone the repository and create a virtual environment:
   ```bash
   python -m venv venv
   venv\Scripts\activate  # Windows PowerShell/CMD (use `source venv/bin/activate` on Mac/Linux)
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and add your LLM credentials (`LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`):
   ```bash
   cp .env.example .env
   ```
3. Generate a cryptographically secure `WEBHOOK_SECRET` and add it to `.env`:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```
4. Start the FastAPI server:
   ```bash
   uvicorn main:app --reload
   ```
5. Open `http://127.0.0/docs` and pass your `WEBHOOK_SECRET` in the `x-webhook-secret` header to test `POST /triage` and `GET /tickets` via Swagger UI.
