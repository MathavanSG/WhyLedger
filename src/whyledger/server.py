"""Expose a repository's WhyLedger over local MCP stdio."""
from typing import Literal

from .memory import Memory


def serve(memory: Memory) -> None:
    from mcp.server.fastmcp import FastMCP

    server = FastMCP("WhyLedger", instructions=(
        "Save only when explicitly asked. Read both original texts to distinguish confirmed "
        "decisions from drafts and questions. Cite the original conversation date and source."
    ))

    @server.tool()
    def save_exchange(prompt: str, response: str, conversation_date: str,
                      source_url: str | None = None) -> dict:
        """Save the original prompt, response, date (YYYY-MM-DD), source, and local embedding."""
        return memory.save_exchange(prompt, response, conversation_date, source_url)

    @server.tool()
    def search_exchanges(query: str | None = None, mode: Literal["keyword", "hybrid"] = "keyword",
                         limit: int = 5, offset: int = 0) -> dict:
        """Search by keyword or hybrid similarity. Omit query for dated history or set limit=0 for counts."""
        return memory.search_exchanges(query, mode, limit, offset)

    server.run(transport="stdio")
