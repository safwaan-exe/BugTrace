import difflib
import hashlib
from pathlib import Path
from .repository import safe_path
from .schemas import ScopedEdit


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
        start, end = 0, len(before)
        location = edit.path
        if isinstance(edit, ScopedEdit):
            lines = before.splitlines(keepends=True)
            if not 1 <= edit.start <= edit.end <= len(lines):
                raise ValueError(f"Invalid edit span in {edit.path}")
            start = sum(map(len, lines[: edit.start - 1]))
            end = start + sum(map(len, lines[edit.start - 1 : edit.end]))
            location = f"{edit.path}:{edit.start}-{edit.end}"
        match = before.find(edit.old, start, end)
        if match < 0 or before.find(edit.old, match + 1, end) >= 0:
            raise ValueError(f"Replacement must match exactly once in {location}")
        after = before[:match] + edit.new + before[match + len(edit.old) :]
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
    for edit in getattr(proposal, "edits", ()):
        if isinstance(edit, ScopedEdit) and (
            not any(
                chunk["path"] == edit.path and chunk["start"] <= edit.start <= edit.end <= chunk["end"]
                for chunk in retrieved
            )
        ):
            raise ValueError(
                f"Edit must stay within one supplied source span; rejected edit: {edit.path}:{edit.start}-{edit.end}"
            )
