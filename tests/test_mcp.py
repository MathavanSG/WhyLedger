import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import whyledger


@unittest.skipUnless(importlib.util.find_spec("mcp"), "MCP extra not installed")
class TransportTest(unittest.IsolatedAsyncioTestCase):
    async def test_save_then_search_and_list_in_fresh_stdio_session(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        async def call(session, name, arguments):
            result = await session.call_tool(name, arguments)
            self.assertFalse(result.isError, str(result.content))
            return result.structuredContent or json.loads(result.content[0].text)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            nested = root / "packages" / "api"
            nested.mkdir(parents=True)
            src = Path(whyledger.__file__).resolve().parents[1]
            tests = Path(__file__).resolve().parent
            params = StdioServerParameters(
                command=sys.executable,
                args=["-c", "from test_memory import FakeEmbedder; import whyledger.memory as storage; "
                      "storage.FastEmbedder = FakeEmbedder; "
                      "from whyledger.__main__ import main; raise SystemExit(main(['serve']))"],
                cwd=nested,
                env={"PYTHONPATH": os.pathsep.join((str(src), str(tests)))},
            )
            async with stdio_client(params) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    info = await session.initialize()
                    self.assertEqual(info.serverInfo.name, "WhyLedger")
                    tools = await session.list_tools()
                    self.assertEqual({tool.name for tool in tools.tools},
                                     {"save_exchange", "search_exchanges"})
                    wednesday = await call(session, "save_exchange", {
                        "prompt": "Confirm the pilot memo?",
                        "response": "Use PDF.",
                        "conversation_date": "2026-12-16",
                        "source_url": "https://example.test/wednesday",
                    })
                    thursday = await call(session, "save_exchange", {
                        "prompt": "Should we switch the pilot back?",
                        "response": "Open question.",
                        "conversation_date": "2026-12-17",
                    })
                    monday = await call(session, "save_exchange", {
                        "prompt": "What is the pilot format?",
                        "response": "Confirmed: use CSV.",
                        "conversation_date": "2026-12-14",
                    })

            async with stdio_client(params) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    history = await call(session, "search_exchanges", {"limit": 2})
                    self.assertEqual(history["results"], [thursday, wednesday])
                    older = await call(session, "search_exchanges", {"offset": 2})
                    self.assertEqual(older["results"], [monday])
                    self.assertEqual(history["total_exchanges"], 3)
                    self.assertEqual(history["embedded_exchanges"], 3)
                    counts = await call(session, "search_exchanges", {"limit": 0})
                    self.assertEqual(counts["results"], [])
                    self.assertEqual(counts["total_exchanges"], 3)
                    keyword = await call(session, "search_exchanges", {"query": "PDF"})
                    self.assertEqual(keyword["results"], [wednesday])
                    hybrid = await call(session, "search_exchanges", {"query": "recap", "mode": "hybrid"})
                    self.assertEqual(hybrid["results"][0], wednesday)

            self.assertTrue((root / ".whyledger" / "memory.sqlite3").is_file())
            self.assertFalse((nested / ".whyledger").exists())
