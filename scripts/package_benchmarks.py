"""Bundle saved synthetic measurements for the static evaluation lab."""

import argparse
import json
from pathlib import Path
from backend.app.execution import valid_report
from backend.app.schemas import RunRequest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", type=Path)
    args = parser.parse_args()
    metadata = json.loads((args.experiment / "experiment.json").read_text(encoding="utf-8"))
    rows = [
        json.loads(line)
        for line in (args.experiment / "results.jsonl").read_text(encoding="utf-8").splitlines()
        if line
    ]
    for row in rows:
        config = RunRequest.model_validate(row["config"])
        if not config.url.startswith("builtin://") or row["experiment"] != metadata["experiment"]:
            parser.error("Only this experiment's built-in synthetic cases can be bundled")
        if row.get("category") == "VERIFIED_FIX":
            for name in ["baseline", "verification", "regression"]:
                outcome = row[name]
                if not outcome["valid"] or not valid_report(outcome["report"], outcome["exit_code"]):
                    parser.error("A claimed fix lacks a valid test report")
    target = Path("apps/web/lib/benchmark-fixture.json")
    target.write_text(
        json.dumps(
            {
                "label": "Prerecorded local experiment",
                "metadata": metadata,
                "source_artifact": (args.experiment / "results.jsonl").as_posix(),
                "results": rows,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Bundled {len(rows)} measured cases; no generated or manually entered performance figures.")


if __name__ == "__main__":
    main()
