import json
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from pathlib import Path
from .repository import EngineError


def command(value: str):
    # Deliberately narrow grammar: pytest file/node selectors, no arbitrary options or shell.
    if not re.fullmatch(
        r"python -m pytest(?: (?:tests(?:/[A-Za-z0-9_./-]+)?(?:\.py)?(?:::[A-Za-z0-9_]+)*|test_[A-Za-z0-9_]+\.py(?:::[A-Za-z0-9_]+)*))+",
        value,
    ):
        raise ValueError(
            "Use python -m pytest tests[/file.py][::test_name]; options and shell syntax are disabled"
        )
    parts = value.split()[3:]
    if any(".." in p or "// " in p for p in parts):
        raise ValueError("Unsafe test selector")
    return ["python", "-m", "pytest", *parts]


def available():
    if not shutil.which("docker"):
        return False
    try:
        return (
            subprocess.run(
                ["docker", "image", "inspect", "bugtrace-runner:local"], capture_output=True, timeout=5
            ).returncode
            == 0
        )
    except (OSError, subprocess.TimeoutExpired):
        return False


def valid_report(report, exit_code):
    if not isinstance(report, dict):
        return False
    keys = ("collected", "errors", "skipped", "passed", "failed")
    if any(type(report.get(k)) is not int or report[k] < 0 for k in keys):
        return False
    return (
        report["collected"] > 0
        and report["errors"] == report["skipped"] == 0
        and report["passed"] + report["failed"] == report["collected"]
        and isinstance(report.get("nodeids"), list)
        and all(isinstance(node, str) for node in report["nodeids"])
        and len(report["nodeids"]) == len(set(report["nodeids"])) == report["collected"]
        and ((exit_code == 0 and report["failed"] == 0) or (exit_code == 1 and report["failed"] > 0))
    )


def run_tests(root: Path, test_command: str, cancel=lambda: False, timeout=60):
    args = command(test_command)
    if not available():
        raise EngineError(
            "TEST_EXECUTION_FAILURE",
            "Docker or bugtrace-runner:local unavailable. Build docker/runner.Dockerfile; host execution is disabled.",
        )
    name = "bugtrace-" + uuid.uuid4().hex
    resolved = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", "bugtrace-runner:local"],
        capture_output=True,
        text=True,
        timeout=5,
    )
    image_id = resolved.stdout.strip()
    if resolved.returncode != 0 or not re.fullmatch(r"sha256:[0-9a-f]{64}", image_id):
        raise EngineError("TEST_EXECUTION_FAILURE", "Could not resolve the Docker runner image ID")
    started = time.monotonic()
    # Only this disposable copy is mounted. Never mount credentials or the original checkout.
    docker = [
        "docker",
        "run",
        "--rm",
        "--name",
        name,
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--pids-limit=64",
        "--memory=512m",
        "--cpus=1",
        "--user=65534:65534",
        "--tmpfs=/tmp:rw,noexec,nosuid,size=64m",
        "--mount",
        f"type=bind,source={root.resolve()},target=/repo,readonly",
        image_id,
        *args,
    ]
    try:
        with tempfile.TemporaryFile() as output:
            process = subprocess.Popen(docker, stdout=output, stderr=subprocess.STDOUT)
            while process.poll() is None:
                if cancel() or time.monotonic() - started > timeout or output.tell() > 1_000_000:
                    subprocess.run(["docker", "kill", name], capture_output=True, timeout=10)
                    process.wait(timeout=10)
                    raise EngineError(
                        "INCONCLUSIVE" if cancel() else "RESOURCE_LIMIT_EXCEEDED",
                        "Execution cancelled or exceeded time/log limit",
                    )
                time.sleep(0.1)
            output.seek(0)
            log = output.read(100000).decode("utf-8", errors="replace")
        # Runner emits a machine-readable report from a trusted pytest plugin.
        marker = re.search(r"BUGTRACE_REPORT=(\{[^\n]+\})", log)
        report = json.loads(marker.group(1)) if marker else None
        valid = valid_report(report, process.returncode)
        return {
            "exit_code": process.returncode,
            "log": log,
            "duration": time.monotonic() - started,
            "valid": valid,
            "report": report,
            "command": test_command,
            "image": "bugtrace-runner:local",
            "image_id": image_id,
        }
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=10)
