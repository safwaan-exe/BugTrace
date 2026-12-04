import difflib
import hashlib
from pathlib import Path
from .repository import safe_path


def test_integrity(root: Path):
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*")
        if p.is_file()
        and ".git" not in p.parts
        and ("test" in p.name.lower() or p.suffix in {".toml", ".ini", ".cfg", ".yaml", ".yml"})
    }


def validate_edits(root, edits):
    changes = []
    seen = set()
    for edit in edits:
        path = safe_path(root, edit.path)
        if (
            edit.path in seen
            or path.suffix != ".py"
            or any("test" in p.lower() for p in Path(edit.path).parts)
        ):
            raise ValueError("Only unique Python source files may be patched; tests are immutable")
        seen.add(edit.path)
        if not path.is_file() or path.stat().st_size > 200000:
            raise ValueError("Missing or oversized source")
        before = path.read_text(encoding="utf-8")
        matches = before.count(edit.old)
        if matches != 1:
            raise ValueError(f"Replacement must match exactly once ({edit.path}: found {matches} matches)")
        after = before.replace(edit.old, edit.new, 1)
        if len(after) > 200000:
            raise ValueError("Patch exceeds source limit")
        # Parsing does not execute the source.
        compile(after, edit.path, "exec", flags=1024)
        changes.append((path, before, after))
    diff = "".join(
        "".join(
            difflib.unified_diff(
                a.splitlines(True),
                b.splitlines(True),
                fromfile="a/" + p.relative_to(root).as_posix(),
                tofile="b/" + p.relative_to(root).as_posix(),
            )
        )
        for p, a, b in changes
    )
    if len(diff) > 40000:
        raise ValueError("Patch too large")
    return changes, diff


def validate_evidence(proposal, retrieved):
    for hypothesis in proposal.hypotheses:
        for evidence in hypothesis.evidence:
            if evidence.end < evidence.start or not any(
                c["path"] == evidence.path and c["start"] <= evidence.start <= evidence.end <= c["end"]
                for c in retrieved
            ):
                raise ValueError("Evidence is outside retrieved source ranges")
