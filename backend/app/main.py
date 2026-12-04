import asyncio
import json
import secrets
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, Response
from .config import settings
from .schemas import RunRequest, RepositoryRequest, BenchmarkRequest
from .persistence import Store, now
from .workflow import Engine
from . import execution, model
from .repository import metadata, EngineError
from .evaluation import metrics

app = FastAPI(title="BugTrace local engine", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-BugTrace-Token"],
)
store = Store(settings.data)
engine = Engine(store)
pool = ThreadPoolExecutor(max_workers=1)
token = secrets.token_urlsafe(32)
busy = threading.Lock()


@app.middleware("http")
async def local_guard(request: Request, call_next):
    host = request.headers.get("host", "").split(":")[0]
    origin = request.headers.get("origin")
    if host not in {"localhost", "127.0.0.1"}:
        return Response("Invalid host", status_code=403)
    if origin and origin not in settings.origins:
        return Response("Origin not allowed; configure BUGTRACE_ORIGINS", status_code=403)
    public = request.url.path == "/api/v1/health" or request.method == "OPTIONS"
    if not public and not secrets.compare_digest(request.headers.get("x-bugtrace-token", ""), token):
        return Response("Connect using the health handshake first", status_code=401)
    return await call_next(request)


def get_run(rid):
    run = store.get(rid)
    if not run:
        raise HTTPException(404, "Run not found")
    return run


@app.get("/api/v1/health")
def health():
    return {"status": "ok", "version": "0.1.0", "token": token, "protocol": 1}


@app.get("/api/v1/capabilities")
def capabilities():
    return {
        "execution": execution.available(),
        "languages": ["python"],
        "model": model.models(),
        "sandbox": "Docker only",
        "default_model": settings.model,
        "defaults": {
            "context": settings.context,
            "max_tokens": settings.max_tokens,
            "timeout": settings.timeout,
            "attempts": settings.attempts,
        },
        "limits": {"files": 5000, "bytes": 50000000, "attempts": 3},
    }


@app.get("/api/v1/models")
def models():
    return model.models()


@app.post("/api/v1/repositories/validate")
def validate_repository(request: RepositoryRequest):
    try:
        return metadata(request)
    except EngineError as exc:
        raise HTTPException(422, {"category": exc.category, "message": str(exc)}) from exc


def new_run(request):
    rid = uuid.uuid4().hex
    run = {
        "id": rid,
        "status": "running",
        "created_at": now(),
        "config": request.model_dump(),
        "approved": False,
        "retrieval": [],
        "hypotheses": [],
        "model_calls": [],
    }
    store.save(run)
    store.event(rid, "validate_request", "complete")
    return run


def job(rid):
    try:
        engine.execute(rid)
    finally:
        busy.release()


@app.post("/api/v1/runs", status_code=202)
def start_run(request: RunRequest):
    try:
        execution.command(request.test_command)
        execution.command(request.regression_command)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if not busy.acquire(blocking=False):
        raise HTTPException(409, "One local job is already running; cancel or wait")
    run = new_run(request)
    pool.submit(job, run["id"])
    return run


@app.get("/api/v1/runs/{rid}")
def detail(rid: str):
    return dict(get_run(rid), events=store.events(rid))


@app.get("/api/v1/history")
def history():
    return store.history()


@app.post("/api/v1/runs/{rid}/cancel")
def cancel(rid: str):
    run = get_run(rid)
    if run["status"] == "running":
        engine.cancelled.add(rid)
        store.event(rid, "cancel", "requested")
    return {"status": "requested" if run["status"] == "running" else run["status"]}


@app.get("/api/v1/runs/{rid}/events")
async def events(rid: str, request: Request, after: int = 0):
    get_run(rid)

    async def stream():
        cursor = after
        while not await request.is_disconnected():
            for event in store.events(rid, cursor):
                cursor = event["id"]
                yield f"id: {cursor}\ndata: {json.dumps(event)}\n\n"
            if get_run(rid)["status"] != "running":
                break
            yield ": heartbeat\n\n"
            await asyncio.sleep(0.5)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.post("/api/v1/runs/{rid}/approve")
def approve(rid: str):
    run = get_run(rid)
    if run["status"] == "running" or not run.get("patch"):
        raise HTTPException(409, "A completed patch is required")
    run["approved"] = True
    store.save(run)
    return {"approved": True}


@app.get("/api/v1/runs/{rid}/artifacts")
def artifacts(rid: str):
    run = get_run(rid)
    if not run.get("approved"):
        raise HTTPException(403, "Approve patch export after review")
    return {"patch": run.get("patch"), "commit": run.get("commit"), "category": run.get("category")}


@app.get("/api/v1/benchmarks")
def cases():
    return [json.loads(line) for line in Path("benchmarks/manifest.jsonl").read_text().splitlines() if line]


@app.get("/api/v1/benchmarks/results")
def results():
    rows = store.results()
    return {"results": rows, "summary": metrics(rows)}


def benchmark_job(request, bid):
    try:
        for case in cases():
            for strategy in request.strategies:
                config = RunRequest(
                    url="builtin://" + case["id"],
                    issue=case["issue"],
                    model=request.model,
                    strategy=strategy,
                    test_command=case["test_command"],
                    context=request.context,
                    max_tokens=request.max_tokens,
                    timeout=request.timeout,
                    attempts=request.attempts,
                )
                run = new_run(config)
                engine.execute(run["id"], Path("benchmarks/fixtures") / case["id"])
                result = store.get(run["id"])
                result.update(
                    case=case["id"], strategy=strategy, experiment=bid, ground_truth=case["ground_truth"]
                )
                store.benchmark(result)
    finally:
        busy.release()


@app.post("/api/v1/benchmarks/execute", status_code=202)
def benchmark(request: BenchmarkRequest):
    if not busy.acquire(blocking=False):
        raise HTTPException(409, "Another job is running")
    bid = uuid.uuid4().hex
    pool.submit(benchmark_job, request, bid)
    return {"experiment": bid, "status": "queued", "case_count": len(cases())}
