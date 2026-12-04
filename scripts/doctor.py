"""Read-only readiness check; never installs tools or downloads models."""

import argparse
import importlib.metadata
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path


def inspect(model):
    rows = []

    def record(name, ok, detail):
        rows.append(dict(check=name, ok=bool(ok), detail=detail))

    def command(args):
        try:
            result = subprocess.run(args, capture_output=True, text=True, timeout=15)
            return result.returncode == 0, result.stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            return False, ""

    root = Path(__file__).resolve().parents[1]
    record("Python", sys.version_info >= (3, 10), sys.version.split()[0])
    for name in ["node", "npm", "git"]:
        executable = shutil.which(name)
        ok, version = command([executable, "--version"]) if executable else (False, "")
        if name == "node" and ok:
            ok = int(version.lstrip("v").split(".")[0]) >= 22
        record(name, ok, version or f"Install {name} and reopen PowerShell")
    for package in ["fastapi", "uvicorn", "langgraph", "pytest", "ruff"]:
        try:
            record(package, True, importlib.metadata.version(package))
        except importlib.metadata.PackageNotFoundError:
            record(package, False, "Run scripts/setup.ps1")
    record(
        "frontend dependencies",
        (root / "node_modules/next/package.json").exists()
        or (root / "apps/web/node_modules/next/package.json").exists(),
        "Run npm ci if missing",
    )
    ok, output = command(["docker", "info", "--format", "{{.OSType}}"])
    record(
        "Docker Linux engine", ok and output == "linux", output or "Start Docker Desktop; check wsl --status"
    )
    ok, output = command(["docker", "image", "inspect", "--format", "{{.Id}}", "bugtrace-runner:local"])
    record("runner image", ok, output or "Run scripts/setup.ps1 -BuildRunner")
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open("http://127.0.0.1:11434/api/tags", timeout=10) as response:
            models = json.load(response).get("models", [])
        local = [
            m["name"]
            for m in models
            if not m.get("remote_host")
            and not m.get("remote_model")
            and ":cloud" not in m["name"]
            and "-cloud" not in m["name"]
        ]
        record("local Ollama model", model in local, f"Selected {model}; installed: {', '.join(local)}")
    except (OSError, ValueError):
        record("local Ollama model", False, "Start Ollama; check ollama list")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="qwen2.5-coder:3b")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    rows = inspect(args.model)
    for row in rows:
        print(f"{'PASS' if row['ok'] else 'FAIL'} {row['check']}: {row['detail']}")
    ready = all(row["ok"] for row in rows)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(dict(ready=ready, checks=rows), indent=2) + "\n", encoding="utf-8")
    print("READY for live checks" if ready else "NOT READY: resolve failed checks above")
    raise SystemExit(0 if ready else 1)


if __name__ == "__main__":
    main()
