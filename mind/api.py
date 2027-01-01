import json
import logging
import secrets
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .github import Problem, ingest, validate, validate_scope
from .guides import guide
from .search import Index, enabled
from .structure import analyze

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
app = FastAPI(title="RepoMind", docs_url=None, redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=4096, compresslevel=3)
jobs = {}
lock = threading.Lock()
worker = ThreadPoolExecutor(1)
queries = threading.BoundedSemaphore(3)
exports = threading.BoundedSemaphore(2)
events = deque()
log = logging.getLogger("uvicorn.error")


class Submission(BaseModel):
    scope: str = Field(default="", max_length=240)
    url: str = Field(min_length=1, max_length=200)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500, pattern=r"\S")
    finding: int | None = Field(default=None, ge=0)
    history: list[str] = Field(default_factory=list, max_length=4)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        if not request.headers.get("content-type", "").startswith("application/json"):
            return JSONResponse({"detail": "JSON required"}, 415)
        size = request.headers.get("content-length", "")
        if (
            not size.isdigit()
            or len(size) > 6
            or int(size) > 8192
            or "transfer-encoding" in request.headers
        ):
            return JSONResponse({"detail": "Body exceeds 8 KB"}, 413)
        if request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "Cross-site request blocked"}, 403)
        now = time.monotonic()
        with lock:
            while events and events[0] < now - 60:
                events.popleft()
            if len(events) >= 40:
                return JSONResponse({"detail": "Busy. Retry in one minute."}, 429)
            events.append(now)
    resp = await call_next(request)
    resp.headers.update(
        {
            "Content-Security-Policy": (
                "default-src 'self'; script-src 'self'; "
                "worker-src 'none'; connect-src 'self' https://text.pollinations.ai/openai "
                "https://api.apisfreellm.com/v1/chat/completions; "
                "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
            ),
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Cache-Control": "no-store",
        }
    )
    return resp


def process(job, url, scope=""):
    def status(stage):
        job.update(status=stage)

    try:
        d = ingest(url, status, scope=scope) if scope else ingest(url, status)
        status("Parsing modules and checking dependencies")
        analyze(d)
        status("Building search index")
        index = Index(d)
        d.update(
            chunks=len(index.items),
            indexedBytes=sum(len(s.encode()) for s in d["files"].values()),
            partial=d.get("treePartial", False) or len(d["files"]) < d["eligible"],
            search="FTS5 + reranking" if index.large else "Qdrant + lexical",
            embedding="Provider"
            if index.remote
            else "Potion 8M"
            if index.local is not None
            else "Local concepts",
            truncated=index.truncated,
            chat=enabled("CHAT"),
            docs=guide(d),
            onboarding=guide(d, True),
        )
        job.update(index=index, result=d, state="ready", status="Ready")
        log.info(
            json.dumps(dict(event="indexed", files=len(d["files"]), chunks=d["chunks"]))
        )
    except Exception as e:
        log.warning(json.dumps(dict(event="import_failed", type=type(e).__name__)))
        job.update(
            state="error",
            status=str(e)
            if isinstance(e, Problem)
            else "Unable to finish import. Check network access or try a smaller project.",
        )


@app.get("/health")
def health():
    return {
        "status": "ok",
        "chat": enabled("CHAT"),
        "hostedChat": None if enabled("CHAT") else "Pollinations Classic",
        "hostedFallback": None if enabled("CHAT") else "APIsFreeLLM",
        "embeddings": enabled("EMBED"),
    }


@app.post("/api/jobs", status_code=202)
def submit(body: Submission):
    try:
        validate(body.url)
        validate_scope(body.scope)
    except Problem as e:
        raise HTTPException(422, str(e)) from e
    with lock:
        if sum(j["state"] == "running" for j in jobs.values()) >= 3:
            raise HTTPException(429, "Import queue full. Retry shortly.")
        while len(jobs) >= 5:
            del jobs[next(k for k, v in jobs.items() if v["state"] != "running")]
        key = secrets.token_urlsafe(24)
        job = jobs[key] = dict(state="running", status="Queued")
        worker.submit(process, job, body.url, body.scope)
        return {"id": key}


def lookup(key):
    with lock:
        if key not in jobs:
            raise HTTPException(404, "Session expired. Analyze the repository again.")
        return jobs[key]


@app.get("/api/jobs/{key}")
def poll(key: str, compact: bool = False):
    j = lookup(key).copy()
    j.pop("index", None)
    if j["state"] == "ready":
        if compact:
            result = j["result"]
            j["result"] = dict(result, files=dict.fromkeys(result["files"]))
        if not exports.acquire(False):
            raise HTTPException(429, "Snapshot busy. Retry shortly.")
        try:
            return JSONResponse(j)
        finally:
            exports.release()
    return j


@app.get("/api/jobs/{key}/file")
def source(key: str, path: str):
    j = lookup(key)
    if j["state"] != "ready":
        raise HTTPException(409, "Index unavailable.")
    result = j["result"]
    if path not in result["files"]:
        raise HTTPException(404, "File outside this snapshot.")
    return dict(
        repo=result["repo"], sha=result["sha"], path=path, text=result["files"][path]
    )


@app.post("/api/jobs/{key}/ask")
def ask(key: str, body: Question):
    j = lookup(key)
    if j["state"] != "ready":
        raise HTTPException(409, "Index unavailable.")
    if not queries.acquire(False):
        raise HTTPException(429, "Assistant busy. Retry shortly.")
    try:
        focus = None
        if body.finding is not None:
            issues = j["result"]["issues"]
            if body.finding >= len(issues):
                raise HTTPException(422, "Unknown finding")
            focus = issues[body.finding]
        return j["index"].ask(body.question.strip(), body.history, focus=focus)
    finally:
        queries.release()


app.mount("/", StaticFiles(directory=ROOT / "web", html=True))
