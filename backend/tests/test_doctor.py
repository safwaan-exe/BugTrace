import io
import json
from types import SimpleNamespace
import pytest
from scripts import doctor


@pytest.mark.parametrize(
    "engine,remote,expected", [("linux", False, True), ("windows", False, False), ("linux", True, False)]
)
def test_readiness_requires_linux_and_local_model(monkeypatch, engine, remote, expected):
    monkeypatch.setattr(doctor.shutil, "which", lambda name: name)
    monkeypatch.setattr(doctor.importlib.metadata, "version", lambda name: "1.0")

    def run(args, **kwargs):
        output = {"node": "v24.0.0", "npm": "11.0.0", "git": "git version 2.0"}.get(args[0], "")
        if args[:2] == ["docker", "info"]:
            output = engine
        elif args[:3] == ["docker", "image", "inspect"]:
            output = "sha256:example"
        return SimpleNamespace(returncode=0, stdout=output)

    class Opener:
        def open(self, url, timeout):
            data = {"models": [{"name": "selected:local", "remote_host": "cloud" if remote else None}]}
            return io.BytesIO(json.dumps(data).encode())

    monkeypatch.setattr(doctor.subprocess, "run", run)
    monkeypatch.setattr(doctor.urllib.request, "build_opener", lambda *args: Opener())
    checks = doctor.inspect("selected:local")
    services = [row for row in checks if row["check"] in {"Docker Linux engine", "local Ollama model"}]
    assert all(row["ok"] for row in services) is expected
