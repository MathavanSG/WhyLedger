"""Local embeddings with a persistent model cache."""
import os
from pathlib import Path


class FastEmbedder:
    name = "BAAI/bge-small-en-v1.5"

    def __init__(self):
        self._model = None

    def encode(self, texts: list[str]) -> list[list[float]]:
        if self._model is None:
            try:
                from fastembed import TextEmbedding
            except ImportError as exc:
                raise ValueError("Embedding support requires FastEmbed. Reinstall WhyLedger from this checkout.") from exc
            cache = Path(os.environ.get("FASTEMBED_CACHE_PATH", Path.home() / ".cache" / "whyledger"))
            try:
                self._model = TextEmbedding(model_name=self.name, cache_dir=str(cache), threads=2)
            except (OSError, RuntimeError, ValueError) as exc:
                raise ValueError(f"Could not load the local embedding model: {exc}") from exc
        return [vector.tolist() for vector in self._model.embed(texts)]
