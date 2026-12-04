import ast
import math
import re
from collections import Counter
from pathlib import Path
from .repository import EXCLUDED


def tokens(text):
    return re.findall(r"[a-z0-9]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", text).lower())


def index(root: Path):
    chunks, errors = [], []
    for path in sorted(root.rglob("*.py")):
        relative = path.relative_to(root)
        if any(p in EXCLUDED or p.startswith(".") for p in relative.parts) or path.is_symlink():
            continue
        if path.stat().st_size > 200000:
            continue
        source = path.read_text(encoding="utf-8", errors="replace")
        lines = source.splitlines()
        try:
            tree = ast.parse(source)
        except SyntaxError:
            errors.append(relative.as_posix())
            continue
        nodes = [
            n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        ]
        if not nodes and lines:
            nodes = [tree]
        imports = [ast.unparse(n) for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
        for node in nodes:
            start, end = getattr(node, "lineno", 1), getattr(node, "end_lineno", len(lines))
            chunks.append(
                {
                    "path": relative.as_posix(),
                    "start": start,
                    "end": end,
                    "symbol": getattr(node, "name", "<module>"),
                    "source": "\n".join(lines[start - 1 : end]),
                    "imports": imports,
                    "is_test": path.name.startswith("test_") or path.name.endswith("_test.py"),
                }
            )
    return chunks, errors


def retrieve(chunks, query, limit=10, lexical_only=False):
    if not chunks:
        return []
    docs = [tokens(c["path"] + " " + c["symbol"] + " " + c["source"]) for c in chunks]
    avg = sum(map(len, docs)) / len(docs)
    counts = Counter(t for d in docs for t in set(d))
    terms = tokens(query)
    identifiers = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", query.lower()))
    results = []
    for chunk, doc in zip(chunks, docs):
        freq = Counter(doc)
        score = sum(
            math.log(1 + (len(docs) - counts[t] + 0.5) / (counts[t] + 0.5))
            * freq[t]
            * 2.5
            / (freq[t] + 1.5 * (0.25 + 0.75 * len(doc) / max(avg, 1)))
            for t in terms
            if freq[t]
        )
        methods = ["BM25"]
        exact = frame = path_match = False
        if not lexical_only:
            exact = chunk["symbol"].lower() in identifiers
            if exact:
                score += 12
                methods.append("exact symbol")
            if chunk["path"] in query or Path(chunk["path"]).name in query:
                path_match = True
                score += 8
                methods.append("path match")
            for path, line in re.findall(r"([\w/.-]+\.py)[\":, ]+(?:line )?(\d+)", query):
                if chunk["path"].endswith(path) and chunk["start"] <= int(line) <= chunk["end"]:
                    frame = True
                    score += 20
                    methods.append("stack frame")
            if chunk["is_test"] and any(t in chunk["symbol"].lower() for t in terms if len(t) > 3):
                score += 2
                methods.append("related test")
        results.append(
            {
                **chunk,
                "score": round(score, 4),
                "method": ", ".join(methods),
                "reason": "Matched issue tokens and " + ", ".join(methods),
                "structural_rank": [int(frame), int(exact), int(path_match)],
            }
        )
    return sorted(
        results,
        key=lambda c: (*(-rank for rank in c["structural_rank"]), -c["score"], c["path"], c["start"]),
    )[:limit]
