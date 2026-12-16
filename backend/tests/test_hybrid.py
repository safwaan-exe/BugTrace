from pathlib import Path

import pytest

from backend.app.hybrid import HybridRetriever
from backend.app.retrieval import index


def test_hybrid_cache_reuses_vectors_and_invalidates_on_model_change(tmp_path, monkeypatch):
    pytest.importorskip("faiss")
    np = pytest.importorskip("numpy")
    monkeypatch.setattr(HybridRetriever, "model_digest", lambda self: "original")
    calls = []

    def embed(self, inputs):
        calls.append(inputs)
        return np.array(
            [[1, 0] if "logic.py" in text or "inclusive" in text else [0, 1] for text in inputs],
            dtype=np.float32,
        )

    monkeypatch.setattr(HybridRetriever, "embed", embed)
    chunks, _ = index(Path("benchmarks/fixtures/boundary"))
    search = HybridRetriever("local", tmp_path)
    cold, timing = search.rank(chunks, "inclusive_range endpoint", "revision")
    assert timing["cache_hit"] is False
    assert cold[0]["path"] == "logic.py"
    assert len(calls) == 2
    warm, timing = search.rank(chunks, "inclusive_range endpoint", "revision")
    assert timing["cache_hit"] is True
    assert warm == cold
    assert len(calls) == 3
    monkeypatch.setattr(HybridRetriever, "model_digest", lambda self: "changed")
    _, timing = HybridRetriever("local", tmp_path).rank(chunks, "inclusive_range endpoint", "revision")
    assert timing["cache_hit"] is False
    assert len(calls) == 5
