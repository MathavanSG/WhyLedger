# WhyLedger

**Save an exchange today. Find the original decision in your next agent session.**

[![Python 3.11 or later](https://img.shields.io/badge/python-3.11%2B-2563EB)](#installation)
[![Storage: SQLite](https://img.shields.io/badge/storage-SQLite-0F766E)](#stored-data)
[![Embeddings: local](https://img.shields.io/badge/embeddings-local-B45309)](#tools)

WhyLedger saves selected prompt–response pairs in one local SQLite database per repository. Search and listing return the original texts with their date and source. WhyLedger stores exchanges and runs embedding inference locally.

## Video demo

Watch on the [WhyLedger GitHub repository](https://github.com/MathavanSG/WhyLedger#video-demo).

[![Watch the WhyLedger demo](docs/demo/WhyLedger-preview.jpg)](docs/demo/WhyLedger-demo.mp4)

[Watch or download the narrated demo](docs/demo/WhyLedger-demo.mp4) · [English captions](docs/demo/WhyLedger.en.srt)

See WhyLedger save a pilot decision and retrieve it in a fresh agent session, with the original date and source.

## Why WhyLedger

Agent sessions are stateless. Important decisions made in one session — which database to use, which format was confirmed, which approach was ruled out — disappear when the context window closes. WhyLedger gives your agent a persistent, searchable memory of exactly what was said and when.

- **Local-only** — embeddings and storage run entirely on your machine
- **Git-aware** — the database lives at the repository root, never inside nested packages
- **Verbatim** — original prompt and response texts are stored and returned as-is
- **Dated** — every exchange carries the original conversation date, not just a save timestamp

## Quick start

Give your coding agent [`AGENTS.md`](AGENTS.md) and say **"Use AGENTS.md."**

| Say this | What the agent does |
| --- | --- |
| **Save this exchange.** | Stores the original texts, date, source, and one local embedding. |
| **What are the latest rules for the pilot?** | Chooses keyword or hybrid search and reads the dated matches. |
| **List the saved exchanges.** | Browses exchanges in conversation-date order. |

## Installation

Requires Python 3.11+ with SQLite FTS5. Install in a virtual environment.

For the local checkout:

```sh
python -m pip install .
```

Once the official release is available on PyPI:

```sh
python -m pip install whyledger
python -m pip install --upgrade whyledger  # update an existing install
```

For MCP, install `'whyledger[mcp]'` after release or `'.[mcp]'` from the checkout. Start `whyledger serve` from your repository root. An agent with shell access can use the same operations through the commands below. See the [MCP example](examples/mcp.json) for clients that support a working-directory setting.

## Tools

| Tool | Inputs | Returns |
| --- | --- | --- |
| `save_exchange` | `prompt: str`, `response: str`, `conversation_date: str`, optional `source_url: str` | The saved exchange |
| `search_exchanges` | Optional `query: str`, `mode` (`keyword` or `hybrid`), `limit: int = 5`, `offset: int = 0` | Full exchanges and project counts |

**Keyword** uses SQLite FTS5 with Porter stemming for exact wording and identifiers. **Hybrid** combines keyword results with cosine similarity over locally stored embeddings using Reciprocal Rank Fusion. Omit the query to **list** saved exchanges, newest conversation date first. Set `limit=0` for counts only.

```sh
# keyword search
whyledger search-exchanges "pilot rules"

# hybrid search — better for paraphrases and synonyms
whyledger search-exchanges "which deliverable did we agree on?" --mode hybrid

# list recent exchanges, paginated
whyledger search-exchanges --limit 10 --offset 0
```

> [!TIP]
> Use search or listing to collect the evidence, then read both sides of each exchange. A newer question can be relevant even when an older exchange contains the latest confirmed rule.

## Performance

Keyword search uses the local FTS5 index. Listing reads from SQLite. Both skip model inference. Hybrid search embeds the query and compares it with saved vectors, so it reuses the work done at save time. A running MCP server can keep the local model loaded between hybrid searches.

## Stored data

WhyLedger stores exchanges in `.whyledger/memory.sqlite3` at the repository root. The folder is created with mode `0700` and a `.gitignore` that excludes its contents.

| Field | SQLite type | Value |
| --- | --- | --- |
| `id` | `INTEGER` | Generated record ID |
| `prompt`, `response` | `TEXT` | Original texts, verbatim |
| `conversation_date` | `TEXT` | Original date as `YYYY-MM-DD` |
| `source_url` | `TEXT` or `NULL` | Original link, if available |
| `saved_at` | `TEXT` | Generated UTC save timestamp |

Every successful `save_exchange` commits one combined prompt–response embedding in the same SQLite transaction — if embedding fails, nothing is saved. The first save downloads the embedding model if it is not already cached. Later searches reuse the stored vectors. Keyword search and listing run entirely without model inference.

## License

WhyLedger is released under the [MIT License](LICENSE).
