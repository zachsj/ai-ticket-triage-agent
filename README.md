# Autonomous AI Ticket Triage Agent

An event-driven AI microservice built with **Python**, **FastAPI**, **Pydantic**, **SQLite**, **MCP (Model Context Protocol)**, and the **OpenAI SDK** (configured for vendor-agnostic LLM routing across Google Gemini, OpenAI, and Anthropic).

## Architecture & Workflow
1. **Email Ingestion & Webhook Authentication (`POST /triage`):** Receives incoming emails (via **Microsoft Outlook + Make.com** or direct REST clients), verifies requests using constant-time header authentication (`X-Webhook-Secret`), and validates raw payloads via Pydantic.
2. **Context-Aware LLM Reasoning:** Evaluates operational impact, extracts sender/location details, and assigns urgency without brittle keyword rules.
3. **Pydantic Guardrails & Fallbacks:** Enforces strict JSON schema validation, `Literal` enum constraints (`department`, `urgency`), and safe `"Unknown"` defaults for missing fields before database storage.
4. **SQLite Persistence & Real-Time Slack Escalation:** Saves validated ticket records with auto-incrementing IDs into SQLite (`tickets.db`) and automatically posts formatted alerts to Slack via Incoming Webhooks (`SLACK_WEBHOOK_URL`) for `High` and `Critical` incidents.
5. **Audit Endpoint (`GET /tickets`):** Exposes a protected REST endpoint to query and retrieve stored ticket history.
6. **Agentic MCP Query Loop (`mcp_server.py` + `mcp_client.py`):** Exposes live SQLite ticket tools over `stdio` so an LLM-powered MCP client can dynamically discover tools, query recent or critical tickets, and synthesize natural-language summaries.

## MCP Server & Client (`mcp_server.py` & `mcp_client.py`)
* **`mcp_server.py` (MCP Server):** Built with `FastMCP` to expose read-only SQLite ticket tools (`get_recent_tickets`, `get_critical_tickets`) over `stdio` to any MCP-compatible client (such as Claude Desktop, Claude Code, or `mcp_client.py`).
* **`mcp_client.py` (MCP Client):** Connects your configured LLM (`LLM_MODEL`) to `mcp_server.py`, dynamically discovers available tools via `session.list_tools()`, executes LLM-selected tool calls over `stdio`, and returns a summarized response. Run `python mcp_client.py` to query your live ticket database.

## Quick Setup
1. Clone the repository and create a virtual environment:
   ```bash
   python -m venv venv
   venv\Scripts\activate  # Windows PowerShell/CMD (use `source venv/bin/activate` on Mac/Linux)
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and add your LLM credentials (`LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`) and optional `SLACK_WEBHOOK_URL`:
   ```bash
   cp .env.example .env
   ```
3. Generate a cryptographically secure `WEBHOOK_SECRET` and add it to `.env`:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```
4. Start the FastAPI server:
   ```bash
   uvicorn main:app --reload --host 0.0.0.0 --port 8000
   ```
5. Open `http://127.0.0` and pass your `WEBHOOK_SECRET` in the `x-webhook-secret` header to test `POST /triage` and `GET /tickets` via Swagger UI.
6. Run the MCP client to query stored tickets using natural language:
   ```bash
   python mcp_client.py
   ```

## Slack Escalation Alerts (Optional)
1. In the **Slack API Dashboard**, create a new app for your workspace and enable **Incoming Webhooks**.
2. Click **Add New Webhook to Workspace**, select your target channel (e.g., `#all-dev` or `#it-alerts`), and copy the generated webhook URL.
3. Paste that URL into `.env` as `SLACK_WEBHOOK_URL`. Whenever a ticket is classified as `High` or `Critical`, the agent automatically posts a formatted alert to that channel.

## Connecting Live Email Triggers (Outlook + Make.com)
1. Deploy the FastAPI service to a cloud host (e.g., Render, Railway, Fly.io, or AWS) to get a permanent HTTPS endpoint—or run `ngrok http 8000` for local development testing.
2. In **Make.com**, connect **Microsoft 365 Email (Watch Messages)** → **HTTP (Make a request)**.
3. Configure the HTTP module to `POST` to `https://<your-deployed-domain>/triage` with `X-Webhook-Secret` in the headers and JSON-escaped `sender_email` and `body` fields.
