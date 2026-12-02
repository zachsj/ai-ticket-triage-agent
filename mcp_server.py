import sqlite3
from mcp.server.fastmcp import FastMCP

# Initialize an MCP server named "TicketTriageMCP"
mcp = FastMCP("TicketTriageMCP")
DB_FILE = "tickets.db"

@mcp.tool()
def get_recent_tickets(limit: int = 10) -> str:
    """Retrieve the most recent support tickets from the SQLite database."""
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM tickets ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        if not rows:
            return "No tickets found in the database."
        return str([dict(row) for row in rows])

@mcp.tool()
def get_critical_tickets() -> str:
    """Retrieve all High or Critical urgency tickets that triggered alerts."""
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM tickets WHERE urgency IN ('High', 'Critical') ORDER BY id DESC"
        ).fetchall()
        if not rows:
            return "No High or Critical tickets found."
        return str([dict(row) for row in rows])

if __name__ == "__main__":
    mcp.run()
