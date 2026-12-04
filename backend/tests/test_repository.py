import pytest
from backend.app import repository
from backend.app.schemas import RepositoryRequest


def test_commit_pinning_and_precheckout_mode_checks(tmp_path, monkeypatch):
    calls = []
    sha = "a" * 40
    monkeypatch.setattr(repository, "metadata", lambda request: {})

    def fake_git(root, *args, **kwargs):
        calls.append(args)
        if args[0] == "ls-tree":
            return "100644 blob " + "b" * 40 + "\tlogic.py"
        if args[0] == "cat-file":
            return "30"
        if args[0] == "rev-parse":
            return sha
        return ""

    monkeypatch.setattr(repository, "git", fake_git)
    assert (
        repository.checkout(RepositoryRequest(url="https://github.com/a/b", ref="main"), tmp_path / "clone")
        == sha
    )
    assert ("checkout", "--detach", "FETCH_HEAD") in calls
    assert calls.index(("ls-tree", "-r", "FETCH_HEAD")) < calls.index(("checkout", "--detach", "FETCH_HEAD"))


@pytest.mark.parametrize("mode", ["120000", "160000"])
def test_reject_symlinks_and_submodules_before_checkout(tmp_path, monkeypatch, mode):
    monkeypatch.setattr(repository, "metadata", lambda request: {})

    def fake_git(root, *args, **kwargs):
        if args[0] == "checkout":
            pytest.fail("Unsafe tree must never be materialized")
        return f"{mode} blob " + "a" * 40 + "\tlink" if args[0] == "ls-tree" else ""

    monkeypatch.setattr(repository, "git", fake_git)
    with pytest.raises(repository.EngineError, match="Symlinks"):
        repository.checkout(RepositoryRequest(url="https://github.com/a/b"), tmp_path / "clone")
