"""Store and search explicitly saved prompt–response exchanges."""
from __future__ import annotations

import math
import re
import sqlite3
import struct
from collections import defaultdict
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Literal, Protocol

from .semantic import FastEmbedder

SCHEMA = """
CREATE TABLE IF NOT EXISTS exchanges (
 id INTEGER PRIMARY KEY, prompt TEXT NOT NULL, response TEXT NOT NULL,
 conversation_date TEXT NOT NULL, source_url TEXT,
 saved_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE INDEX IF NOT EXISTS exchange_date ON exchanges(conversation_date DESC, id DESC);
CREATE VIRTUAL TABLE IF NOT EXISTS exchange_search USING fts5(
 prompt, response, content='exchanges', content_rowid='id',
 tokenize='porter unicode61'
);
CREATE TRIGGER IF NOT EXISTS exchange_insert AFTER INSERT ON exchanges BEGIN
 INSERT INTO exchange_search(rowid,prompt,response) VALUES(new.id,new.prompt,new.response);
END;
CREATE TABLE IF NOT EXISTS exchange_vectors (
 exchange_id INTEGER NOT NULL REFERENCES exchanges(id) ON DELETE CASCADE,
 model TEXT NOT NULL, vector BLOB NOT NULL, PRIMARY KEY(exchange_id,model)
);
"""


class Embedder(Protocol):
    name: str

    def encode(self, texts: list[str]) -> list[list[float]]: ...


def _clean(value: str, label: str, limit: int, *, preserve: bool = False) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text")
    if not preserve:
        value = value.strip()
    if not value.strip() or len(value) > limit or "\0" in value:
        raise ValueError(f"{label} must be nonempty and fit within {limit} characters without NUL bytes")
    return value


def _norm(vec: list[float]) -> list[float]:
    size = math.sqrt(sum(x*x for x in vec))
    if not size or not math.isfinite(size):
        raise ValueError("Embedding must be finite and nonzero")
    return [x / size for x in vec]


class Memory:
    def __init__(self, project: str | Path, embedder: Embedder | None = None):
        root = Path(project).expanduser().resolve(strict=True)
        if not root.is_dir():
            raise ValueError("Project must be an existing directory")
        folder = root / ".whyledger"
        if folder.is_symlink():
            raise ValueError("Project memory directory must not be a symlink")
        folder.mkdir(mode=0o700, exist_ok=True)
        try:
            with (folder / ".gitignore").open("x", encoding="utf-8") as ignore:
                ignore.write("*\n")
        except FileExistsError:
            pass
        self.db = folder / "memory.sqlite3"
        if self.db.is_symlink():
            raise ValueError("Project memory database must not be a symlink")
        self.embedder = embedder if embedder is not None else FastEmbedder()
        with self._connect() as con:
            con.executescript(SCHEMA)

    @contextmanager
    def _connect(self):
        con = sqlite3.connect(self.db, timeout=10)
        try:
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA foreign_keys=ON")
            with con:
                yield con
        finally:
            con.close()

    def save_exchange(self, prompt: str, response: str, conversation_date: str,
                      source_url: str | None = None) -> dict:
        """Save both original texts and their embedding in one transaction."""
        prompt = _clean(prompt, "prompt", 250_000, preserve=True)
        response = _clean(response, "response", 250_000, preserve=True)
        try:
            original_date = date.fromisoformat(conversation_date)
        except (ValueError, TypeError) as exc:
            raise ValueError("conversation_date must be a date in YYYY-MM-DD form") from exc
        if original_date.isoformat() != conversation_date:
            raise ValueError("conversation_date must be a date in YYYY-MM-DD form")
        if source_url is not None:
            source_url = _clean(source_url, "source_url", 4000, preserve=True)

        vector = self._exchange_embedding(f"{prompt}\n{response}")
        packed = struct.pack(f"<{len(vector)}f", *vector)
        with self._connect() as con:
            cursor = con.execute(
                "INSERT INTO exchanges(prompt,response,conversation_date,source_url) VALUES(?,?,?,?)",
                (prompt, response, conversation_date, source_url),
            )
            con.execute("INSERT INTO exchange_vectors VALUES(?,?,?)",
                        (cursor.lastrowid, self.embedder.name, packed))
            return dict(con.execute("SELECT * FROM exchanges WHERE id=?",
                                    (cursor.lastrowid,)).fetchone())

    def search_exchanges(self, query: str | None = None, mode: Literal["keyword", "hybrid"] = "keyword",
                         limit: int = 5, offset: int = 0) -> dict:
        """Search or list exchanges, including their original date and source."""
        if mode not in ("keyword", "hybrid"):
            raise ValueError("mode must be keyword or hybrid")
        if not 0 <= limit <= 20:
            raise ValueError("limit must be between 0 and 20")
        if offset < 0 or (query is not None and offset):
            raise ValueError("offset must be non-negative and is only for listing")
        if query is not None:
            query = _clean(query, "query", 1000)
        query_vector = self._exchange_embedding(query) if query and limit and mode == "hybrid" else None

        with self._connect() as con:
            con.execute("BEGIN")
            total = con.execute("SELECT count(*) FROM exchanges").fetchone()[0]
            indexed = con.execute(
                "SELECT count(*) FROM exchange_vectors WHERE model=?", (self.embedder.name,)
            ).fetchone()[0]
            results = []
            if limit and query is None:
                results = [dict(row) for row in con.execute(
                    "SELECT * FROM exchanges ORDER BY conversation_date DESC, id DESC LIMIT ? OFFSET ?",
                    (limit, offset),
                )]
            elif limit:
                ids = self._rank_exchanges(con, query, query_vector)[:limit]
                if ids:
                    placeholders = ",".join("?" for _ in ids)
                    rows = {row["id"]: dict(row) for row in con.execute(
                        f"SELECT * FROM exchanges WHERE id IN ({placeholders})", ids,
                    )}
                    results = [rows[entry_id] for entry_id in ids]
        return {"mode": "list" if query is None else mode, "results": results,
                "total_exchanges": total, "embedded_exchanges": indexed}

    def _exchange_embedding(self, text: str) -> list[float]:
        vectors = self.embedder.encode([text])
        if len(vectors) != 1:
            raise ValueError("Expected one embedding")
        return _norm(vectors[0])

    def _rank_exchanges(self, con, query: str, query_vector: list[float] | None) -> list[int]:
        words = list(dict.fromkeys(re.findall(r"[^\W_]+", query.lower())))[:24]
        keywords = [word for word in words if word not in {
            "a", "an", "are", "do", "for", "in", "is", "latest", "of", "on",
            "the", "to", "was", "we", "what", "when", "which",
        }]
        expression = " OR ".join(f'"{word}"' for word in keywords or words)
        lexical = [row[0] for row in con.execute(
            "SELECT e.id FROM exchange_search JOIN exchanges e ON e.id=exchange_search.rowid "
            "WHERE exchange_search MATCH ? "
            "ORDER BY bm25(exchange_search), e.conversation_date DESC, e.id DESC LIMIT 30",
            (expression,),
        )] if expression else []
        if query_vector is None:
            return lexical

        import numpy as np

        cached = con.execute(
            "SELECT exchange_id, vector FROM exchange_vectors WHERE model=? ORDER BY exchange_id",
            (self.embedder.name,),
        ).fetchall()
        if not cached:
            return lexical
        ids, blobs = zip(*cached)
        if any(len(blob) != len(query_vector) * 4 for blob in blobs):
            raise ValueError("Stored embedding size does not match the current model")
        matrix = np.frombuffer(b"".join(blobs), dtype="<f4").reshape(len(ids), len(query_vector))
        similarity = matrix @ np.asarray(query_vector, dtype=np.float32)
        semantic = [ids[index] for index in np.argsort(-similarity, kind="stable")[:30]]
        scores = defaultdict(float)
        for ranking in (lexical, semantic):
            for position, entry_id in enumerate(ranking, 1):
                scores[entry_id] += 1 / (60 + position)
        return sorted(scores, key=lambda entry_id: (-scores[entry_id], entry_id))

