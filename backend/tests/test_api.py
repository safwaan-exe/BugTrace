from fastapi.testclient import TestClient
from backend.app.main import app


def test_handshake_and_guard():
    client = TestClient(app, base_url="http://127.0.0.1")
    assert client.get("/api/v1/health", headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.get("/api/v1/health", headers={"Host": "evil.example"}).status_code == 403
    health = client.get("/api/v1/health").json()
    assert health["protocol"] == 1
    assert client.get("/api/v1/history").status_code == 401
    headers = {"X-BugTrace-Token": health["token"]}
    assert client.get("/api/v1/history", headers=headers).status_code == 200
    assert client.get("/api/v1/runs/absent", headers=headers).status_code == 404
    assert client.post("/api/v1/runs", json={"url": "bad"}, headers=headers).status_code == 422
    assert client.get("/api/v1/benchmarks", headers=headers).status_code == 200
    assert (
        client.get("/api/v1/benchmarks/results", headers=headers).json()["summary"]["cost_per_verified_fix"]
        is None
    )
    assert client.get("/openapi.json", headers=headers).status_code == 200


def test_cors_preflight():
    client = TestClient(app, base_url="http://127.0.0.1")
    response = client.options(
        "/api/v1/runs",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "X-BugTrace-Token",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_regression_command_rejects_shell_syntax():
    client = TestClient(app, base_url="http://127.0.0.1")
    headers = {"X-BugTrace-Token": client.get("/api/v1/health").json()["token"]}
    response = client.post(
        "/api/v1/runs",
        headers=headers,
        json=dict(
            url="builtin://boundary",
            model="local",
            issue="Reproduce boundary failure",
            regression_command="python -m pytest tests; whoami",
        ),
    )
    assert response.status_code == 422


def test_artifact_approval_sse_and_cancellation(tmp_path, monkeypatch):
    import backend.app.main as main
    from backend.app.persistence import Store
    from backend.app.workflow import Engine

    local = Store(tmp_path)
    monkeypatch.setattr(main, "store", local)
    monkeypatch.setattr(main, "engine", Engine(local))
    local.save({"id": "unit", "status": "failed", "approved": False, "patch": "unit-test-patch"})
    local.event("unit", "finalize", "failed")
    client = TestClient(main.app, base_url="http://127.0.0.1")
    headers = {"X-BugTrace-Token": client.get("/api/v1/health").json()["token"]}
    assert client.get("/api/v1/runs/unit/artifacts", headers=headers).status_code == 403
    assert client.post("/api/v1/runs/unit/approve", headers=headers).json()["approved"]
    assert client.get("/api/v1/runs/unit/artifacts", headers=headers).json()["patch"] == "unit-test-patch"
    stream = client.get("/api/v1/runs/unit/events", headers=headers)
    assert stream.status_code == 200 and "text/event-stream" in stream.headers["content-type"]
    assert "finalize" in stream.text
    local.save({"id": "pending", "status": "running"})
    assert client.post("/api/v1/runs/pending/cancel", headers=headers).json()["status"] == "requested"
    assert "pending" in main.engine.cancelled
