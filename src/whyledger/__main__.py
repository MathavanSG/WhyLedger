"""Command line entry point."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from .memory import Memory


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="whyledger")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("save-exchange", help="Save and embed an exchange from JSON on stdin")
    search = sub.add_parser("search-exchanges", help="Search or list saved exchanges")
    search.add_argument("query", nargs="?")
    search.add_argument("--mode", choices=("keyword", "hybrid"), default="keyword")
    search.add_argument("--limit", type=int, default=5)
    search.add_argument("--offset", type=int, default=0)
    sub.add_parser("serve", help="Start the local MCP server")
    args = parser.parse_args(argv)
    try:
        workdir = Path.cwd()
        project = next(
            (folder for folder in (workdir, *workdir.parents) if (folder / ".git").exists()),
            workdir,
        )
        if args.command == "serve":
            try:
                import mcp  # noqa: F401
            except ImportError as exc:
                raise ValueError("MCP requires pip install '.[mcp]'") from exc
            from .server import serve
            serve(Memory(project))
            return 0
        memory = Memory(project)
        if args.command == "save-exchange":
            payload = json.load(sys.stdin)
            if not isinstance(payload, dict):
                raise ValueError("Expected an exchange JSON object on stdin")
            try:
                result = memory.save_exchange(**payload)
            except TypeError as exc:
                raise ValueError("Expected prompt, response, conversation_date and optional source_url") from exc
        else:
            result = memory.search_exchanges(args.query, args.mode, args.limit, args.offset)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(f"whyledger: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
