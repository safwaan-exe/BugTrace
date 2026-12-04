import pytest
from backend.app.repository import EngineError
from scripts import replay_public_case as replay


@pytest.mark.parametrize("damage", [None, "tracked", "reproducer", "untracked", "revision"])
def test_cached_replay_requires_intact_pinned_source(tmp_path, monkeypatch, damage):
    root = tmp_path / "run/controls/buggy"
    (root / "tests").mkdir(parents=True)
    (root / "logic.py").write_text("original", encoding="utf-8")
    (root / "tests/test_bugtrace_reproduction.py").write_bytes(b"reproducer")
    if damage == "reproducer":
        (root / "tests/test_bugtrace_reproduction.py").write_bytes(b"modified")
    if damage == "untracked":
        (root / "extra.py").write_text("unexpected", encoding="utf-8")

    def git(path, *args):
        if args[0] == "rev-parse":
            return "wrong" if damage == "revision" else "pinned"
        if args[0] == "remote":
            return "https://github.com/example/project.git"
        if args[0] == "diff" and damage == "tracked":
            raise EngineError("REPOSITORY_ACCESS_FAILURE", "Tracked content changed")
        if args[0] == "ls-files":
            return "logic.py\0"
        return ""

    monkeypatch.setattr(replay, "CACHE_ROOT", tmp_path)
    monkeypatch.setattr(replay, "git", git)
    args = ({"url": "https://github.com/example/project"}, "pinned", "buggy", b"reproducer")
    if damage is None:
        assert replay.cached_source(*args) == root
    else:
        with pytest.raises(RuntimeError, match="No intact previously validated"):
            replay.cached_source(*args)
