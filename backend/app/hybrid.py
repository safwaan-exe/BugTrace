"""Optional local embedding and reciprocal rank fusion for Python chunks."""

import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter

import httpx

from .model import OLLAMA
from .retrieval import retrieve


class HybridRetriever:
    def __init__(self, model: str, cache: Path):
        try:
            import faiss
            import numpy as np
        except ImportError as exc:
            raise RuntimeError('Install BugTrace with the "hybrid" extra to use FAISS') from exc
        self.faiss = faiss
        self.np = np
        self.model = model if ":" in model else model + ":latest"
        self.cache = cache
        self.digest = self.model_digest()

    def model_digest(self):
        response = httpx.get(OLLAMA + "/api/tags", timeout=10, trust_env=False)
        response.raise_for_status()
        for item in response.json()["models"]:
            if (
                item.get("name") == self.model
                and item.get("digest")
                and not item.get("remote_host")
                and not item.get("remote_model")
                and ":cloud" not in self.model.lower()
                and not self.model.lower().endswith("-cloud")
            ):
                return item["digest"]
        raise ValueError(f"Install a local embedding model in Ollama: {self.model}")

    def embed(self, inputs):
        response = httpx.post(
            OLLAMA + "/api/embed",
            json={"model": self.model, "input": inputs, "truncate": True},
            timeout=120,
            trust_env=False,
        )
        response.raise_for_status()
        vectors = self.np.asarray(response.json()["embeddings"], dtype=self.np.float32)
        if not self.valid_vectors(vectors, len(inputs)):
            raise ValueError("Ollama returned invalid embedding vectors")
        self.faiss.normalize_L2(vectors)
        return vectors

    def valid_vectors(self, vectors, count):
        return (
            vectors.ndim == 2
            and vectors.shape[0] == count
            and vectors.shape[1] > 0
            and vectors.dtype == self.np.float32
            and self.np.isfinite(vectors).all()
            and (self.np.linalg.norm(vectors, axis=1) > 0).all()
        )

    def document_vectors(self, chunks, revision):
        documents = [f"search_document: {c['path']}\n{c['symbol']}\n{c['source'][:4000]}" for c in chunks]
        key = hashlib.sha256(json.dumps([revision, self.model, self.digest, documents]).encode()).hexdigest()
        path = self.cache / (key + ".npy")
        try:
            vectors = self.np.load(path, allow_pickle=False)
            if self.valid_vectors(vectors, len(chunks)):
                return vectors, True
        except (OSError, ValueError, EOFError):
            pass
        batches = [self.embed(documents[i : i + 16]) for i in range(0, len(documents), 16)]
        vectors = self.np.concatenate(batches)
        if self.model_digest() != self.digest:
            raise RuntimeError("Ollama embedding model changed while building the cache")
        self.cache.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=self.cache, delete=False) as output:
            temporary = Path(output.name)
        try:
            with temporary.open("wb") as output:
                self.np.save(output, vectors, allow_pickle=False)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
        return vectors, False

    def rank(self, chunks, query, revision, *, lexical=None):
        if not chunks:
            return [], {"cache_hit": False, "index_seconds": 0.0, "query_seconds": 0.0}
        started = perf_counter()
        vectors, hit = self.document_vectors(chunks, revision)
        vector_index = self.faiss.IndexFlatIP(vectors.shape[1])
        vector_index.add(vectors)
        indexed = perf_counter()
        query_vector = self.embed(["search_query: " + query[:8000]])
        if query_vector.shape[1] != vector_index.d or self.model_digest() != self.digest:
            raise RuntimeError("Ollama embedding model changed between indexing and search")
        distances, indices = vector_index.search(query_vector, len(chunks))
        semantic = sorted(zip(distances[0], indices[0]), key=lambda item: (-item[0], item[1]))

        def key(chunk):
            return chunk["path"], chunk["start"], chunk["end"], chunk["symbol"]

        if lexical is None:
            lexical = retrieve(chunks, query, limit=len(chunks), lexical_only=True)
        lexical_ranks = {key(chunk): rank for rank, chunk in enumerate(lexical, 1)}
        fused = []
        for vector_rank, (_, index) in enumerate(semantic, 1):
            chunk = chunks[int(index)]
            lexical_rank = lexical_ranks[key(chunk)]
            score = 1 / (60 + vector_rank) + 1 / (60 + lexical_rank)
            fused.append({**chunk, "score": score, "method": "BM25 + FAISS", "bm25_rank": lexical_rank})
        fused.sort(key=lambda chunk: (-chunk["score"], chunk["bm25_rank"]))
        return fused, {
            "cache_hit": hit,
            "index_seconds": indexed - started,
            "query_seconds": perf_counter() - indexed,
        }
