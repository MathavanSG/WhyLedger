import tempfile
import unittest
from pathlib import Path

from whyledger import Memory


class FakeEmbedder:
    name = "test-model"

    def encode(self, texts):
        return [[1.0, 0.0] if any(word in text for word in ("memo", "recap")) else [0.0, 1.0]
                for text in texts]


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.db = Memory(self.root, FakeEmbedder())

    def test_projects_are_isolated(self):
        other = self.root / "other"
        other.mkdir()
        self.db.save_exchange("What is the pilot format?", "Use PDF.", "2026-12-16")
        outside = Memory(other, FakeEmbedder()).search_exchanges("pilot")
        self.assertEqual(outside["results"], [])
        self.assertEqual(outside["total_exchanges"], 0)

    def test_invalid_exchange_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "response must be nonempty"):
            self.db.save_exchange("Format?", "", "2026-12-16")
        with self.assertRaisesRegex(ValueError, "conversation_date"):
            self.db.save_exchange("Format?", "PDF", "2026-02-30")
        self.assertEqual(self.db.search_exchanges(limit=0)["total_exchanges"], 0)

    def test_rejects_symlink_store(self):
        other = self.root / "other"
        other.mkdir()
        project = self.root / "project"
        project.mkdir()
        (project / ".whyledger").symlink_to(other, target_is_directory=True)
        with self.assertRaises(ValueError):
            Memory(project)

    def test_save_indexes_once_and_keyword_and_listing_do_not_embed(self):
        class RecordingEmbedder(FakeEmbedder):
            def __init__(self):
                self.calls = []

            def encode(self, texts):
                self.calls.extend(texts)
                return super().encode(texts)

        embedder = RecordingEmbedder()
        saved = Memory(self.root, embedder).save_exchange(
            "  Write a memo? ", " PDF\n", "2026-12-16", "https://example.test/wednesday",
        )
        self.assertEqual(embedder.calls, ["  Write a memo? \n PDF\n"])
        self.assertEqual(saved["prompt"], "  Write a memo? ")
        self.assertEqual(saved["response"], " PDF\n")
        self.assertEqual(saved["source_url"], "https://example.test/wednesday")
        reopened = Memory(self.root, embedder)
        self.assertEqual(reopened.search_exchanges()["results"], [saved])
        self.assertEqual(reopened.search_exchanges("PDF")["results"], [saved])
        self.assertEqual(len(embedder.calls), 1)
        self.assertEqual(reopened.search_exchanges("recap", "hybrid")["results"], [saved])
        self.assertEqual(embedder.calls[-1], "recap")
        self.assertEqual(len(embedder.calls), 2)

    def test_failed_embedding_leaves_no_saved_exchange(self):
        class BrokenEmbedder(FakeEmbedder):
            def encode(self, texts):
                raise ValueError("Model unavailable")

        memory = Memory(self.root, BrokenEmbedder())
        with self.assertRaisesRegex(ValueError, "Model unavailable"):
            memory.save_exchange("Format?", "PDF", "2026-12-16")
        counts = memory.search_exchanges(limit=0)
        self.assertEqual((counts["total_exchanges"], counts["embedded_exchanges"]), (0, 0))
