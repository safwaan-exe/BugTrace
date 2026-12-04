"""Real isolation probes. Repository/test code is executed only inside Docker."""

import os
import pytest
from backend.app.execution import run_tests
from backend.app.repository import EngineError

pytestmark = pytest.mark.skipif(
    os.getenv("BUGTRACE_DOCKER_TEST") != "1", reason="Requires real Docker runner"
)


def test_container_restrictions(tmp_path):
    tmp_path.chmod(0o755)
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_isolation.py").write_text(
        """
import os
import socket
from pathlib import Path
import pytest

def test_identity_and_mounts():
    assert os.getuid() == 65534
    with pytest.raises(OSError):
        Path('/blocked-write').write_text('blocked')
    with pytest.raises(OSError):
        Path('/repo/blocked-write').write_text('blocked')
    Path('disposable-write').write_text('allowed')
    status=Path('/proc/self/status').read_text()
    assert 'CapEff:\\t0000000000000000' in status
    assert 'NoNewPrivs:\\t1' in status

def test_limits_and_network():
    assert Path('/sys/fs/cgroup/memory.max').read_text().strip()=='536870912'
    assert Path('/sys/fs/cgroup/pids.max').read_text().strip()=='64'
    quota, period=map(int,Path('/sys/fs/cgroup/cpu.max').read_text().split())
    assert quota == period
    with socket.socket() as connection:
        connection.settimeout(1)
        with pytest.raises(OSError):
            connection.connect(('1.1.1.1',443))
""",
        encoding="utf-8",
    )
    result = run_tests(tmp_path, "python -m pytest tests")
    assert result["valid"] and result["exit_code"] == 0, result["log"]
    assert not (tmp_path / "disposable-write").exists()
    assert not (tmp_path / "blocked-write").exists()


def test_wall_timeout_is_enforced(tmp_path):
    tmp_path.chmod(0o755)
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_slow.py").write_text("import time\ndef test_slow():\n    time.sleep(30)\n")
    with pytest.raises(EngineError, match="time/log limit") as outcome:
        run_tests(tmp_path, "python -m pytest tests", timeout=2)
    assert outcome.value.category == "RESOURCE_LIMIT_EXCEEDED"
