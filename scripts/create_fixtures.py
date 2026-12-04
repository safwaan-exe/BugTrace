import json
from pathlib import Path

cases = [
    (
        "boundary",
        "inclusive_range",
        "return list(range(start, end))",
        "return list(range(start, end + 1))",
        "start, end",
        "inclusive_range(1, 3) == [1, 2, 3]",
        "inclusive_range(3, 1) == []",
        "Inclusive range omits the final boundary",
    ),
    (
        "off-by-one",
        "last_index",
        "return len(items)",
        "return len(items) - 1",
        "items",
        "last_index([4, 5]) == 1",
        "last_index([]) == -1",
        "last_index returns the length rather than the final index",
    ),
    (
        "aggregation",
        "total",
        "return sum(set(values))",
        "return sum(values)",
        "values",
        "total([2, 2, 3]) == 7",
        "total([]) == 0",
        "total loses duplicate amounts during aggregation",
    ),
    (
        "null-handling",
        "display_name",
        "return name.strip()",
        'return name.strip() if name is not None else "Anonymous"',
        "name",
        'display_name(None) == "Anonymous"',
        'display_name(" Ada ") == "Ada"',
        "display_name crashes for a missing name",
    ),
    (
        "validation",
        "valid_age",
        "return age > 0",
        "return age >= 0",
        "age",
        "valid_age(0) is True",
        "valid_age(-1) is False",
        "valid_age rejects zero although it is a valid boundary",
    ),
    (
        "wrong-call",
        "highest",
        "return min(values)",
        "return max(values)",
        "values",
        "highest([2, 9, 3]) == 9",
        "highest([4, 4]) == 4",
        "highest calls the wrong aggregation function",
    ),
    (
        "regression-trap",
        "divide",
        "return 0 if numerator == 0 else numerator / denominator",
        "return numerator / denominator",
        "numerator, denominator",
        "raises_zero_division()",
        "divide(3, 2) == 1.5",
        "divide must reject zero denominator even with zero numerator",
    ),
]
manifest = []
for cid, fn, old, new, args, assertion, regression, issue in cases:
    root = Path("benchmarks/fixtures") / cid
    (root / "tests").mkdir(parents=True, exist_ok=True)
    source = f"def {fn}({args}):\n    {old}\n"
    tests = f"from logic import {fn}\n\n"
    if cid == "regression-trap":
        tests += "import pytest\n\ndef test_failure():\n    with pytest.raises(ZeroDivisionError):\n        divide(0, 0)\n"
    else:
        tests += f"def test_failure():\n    assert {assertion}\n"
    if cid == "off-by-one":
        tests += "\ndef test_regression():\n    values = [4, 5]\n    last_index(values)\n    assert values == [4, 5]\n"
    else:
        tests += f"\ndef test_regression():\n    assert {regression}\n"
    (root / "logic.py").write_text(source)
    (root / "tests/test_logic.py").write_text(tests)
    manifest.append(
        dict(
            id=cid,
            issue=issue,
            test_command="python -m pytest tests/test_logic.py::test_failure",
            ground_truth=dict(path="logic.py", line=2),
            expected_edit=dict(path="logic.py", old=old, new=new),
        )
    )
Path("benchmarks/manifest.jsonl").write_text("\n".join(json.dumps(x) for x in manifest) + "\n")
root = Path("examples/seeded-python-bugs")
(root / "tests").mkdir(exist_ok=True)
for src in [
    Path("benchmarks/fixtures/boundary/logic.py"),
    Path("benchmarks/fixtures/boundary/tests/test_logic.py"),
]:
    (root / ("tests/" + src.name if src.parent.name == "tests" else src.name)).write_text(src.read_text())
fixture = {
    "id": "sample",
    "label": "Prepared example — expected outcomes, Docker execution not recorded",
    "issue": manifest[0]["issue"],
    "source": (root / "logic.py").read_text(),
    "test": (root / "tests/test_logic.py").read_text(),
    "patch": "--- a/logic.py\n+++ b/logic.py\n@@ -1,2 +1,2 @@\n def inclusive_range(start, end):\n-    return list(range(start, end))\n+    return list(range(start, end + 1))\n",
    "expected_before": "test_failure: FAIL (final endpoint is missing)",
    "expected_after": "test_failure and test_regression: expected PASS; not executed here",
    "ground_truth": manifest[0]["ground_truth"],
    "hypothesis": "Python range excludes its stop value. Incrementing the stop preserves an inclusive API.",
    "evidence": {"path": "logic.py", "start": 1, "end": 2},
    "stages": ["Bug report", "Retrieved source", "Diagnosis", "Patch review", "Expected verification"],
}
fixture_path = Path("apps/web/lib/demo-fixture.json")
if fixture_path.exists():
    previous = json.loads(fixture_path.read_text(encoding="utf-8"))
    if "recording" in previous:
        if any(previous[key] != fixture[key] for key in ["source", "test", "patch"]):
            raise ValueError("The recorded demo is stale. Record a new real repair before replacing it.")
        fixture = previous
fixture_path.write_text(json.dumps(fixture, indent=2) + "\n", encoding="utf-8")
