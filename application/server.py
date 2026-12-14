"""
Local chat UI for AWS Ops Agent (API namespace: devops-agent).

A small FastAPI server that relays chat to an Ops Agent Space and streams the answer
to a single-page UI (static/index.html, no build step).

SECURITY MODEL - read before changing the bind address
  The agent behind this UI can read logs and resources of the whole AWS account, and
  every question is billed. So this server is meant for ONE local user:
    * binds to 127.0.0.1 only (run.py refuses anything else unless --allow-remote)
    * every request must present the per-run access token (printed at start-up, stored
      in an HttpOnly cookie after the first visit)
    * the Host header must be 127.0.0.1/localhost (blocks DNS rebinding)
    * state-changing requests must come from the same origin (blocks CSRF)
    * the UI never uses innerHTML for model output (blocks XSS from log contents)
"""

import hmac
import json
import logging
import os
import re
import secrets
from typing import Any, Dict, Iterator, Optional

import boto3
from botocore.exceptions import ClientError
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, Field

logger = logging.getLogger("ops-agent-ui")

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(os.path.dirname(HERE), "config.json")  # written by ../installer.py
REGION = os.environ.get("OPS_AGENT_REGION", "us-west-2")
COOKIE = "ops_agent_ui"
MAX_MESSAGE_CHARS = 8000

ACCESS_TOKEN = os.environ.get("OPS_AGENT_UI_TOKEN") or secrets.token_urlsafe(24)
ALLOWED_HOSTS = {"127.0.0.1", "localhost", "[::1]"}


def agent_space_id() -> str:
    """Agent Space from env, else from the installer's config.json."""
    value = os.environ.get("OPS_AGENT_SPACE_ID")
    if value:
        return value
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            value = json.load(f).get("agent_space_id")
    except (FileNotFoundError, json.JSONDecodeError):
        value = None
    if not value:
        raise HTTPException(
            503,
            "No Agent Space configured. Run ../installer.py or set OPS_AGENT_SPACE_ID.",
        )
    return value


_clients: Dict[str, Any] = {}


def ops_client():
    if "ops" not in _clients:
        _clients["ops"] = boto3.client("devops-agent", region_name=REGION)
    return _clients["ops"]


def caller_user_id() -> str:
    """Chat userId. The API only accepts [a-zA-Z0-9_.-]+, so an IAM ARN cannot be used
    as is: take the user/role-session name from it and replace anything else."""
    if "user" not in _clients:
        arn = boto3.client("sts", region_name=REGION).get_caller_identity()["Arn"]
        name = arn.rsplit("/", 1)[-1]
        _clients["user"] = re.sub(r"[^a-zA-Z0-9_.-]", "-", name) or "operator"
    return _clients["user"]


# ------------------------------------------------------------------ guards
def _host_ok(host_header: str) -> bool:
    host = host_header.rsplit(":", 1)[0] if host_header.count(":") == 1 else host_header
    if host_header.startswith("["):  # [::1]:8080
        host = host_header.split("]")[0] + "]"
    return host in ALLOWED_HOSTS


def _token_ok(candidate: Optional[str]) -> bool:
    return bool(candidate) and hmac.compare_digest(candidate, ACCESS_TOKEN)


async def guard(request: Request) -> None:
    if not _host_ok(request.headers.get("host", "")):
        raise HTTPException(403, "Bad Host header")
    if not _token_ok(request.cookies.get(COOKIE)):
        raise HTTPException(401, "Missing or invalid access token")
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        # Same-origin only. A missing Origin is rejected too: browsers send it on POST.
        if not origin or origin.split("://", 1)[-1] != request.headers.get("host"):
            raise HTTPException(403, "Cross-origin request rejected")
        if request.headers.get("x-requested-with") != "ops-agent-ui":
            raise HTTPException(403, "Missing X-Requested-With header")


app = FastAPI(title="Ops Agent Chat", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    # Vite emits external hashed scripts/styles only, so no 'unsafe-inline' is needed.
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; script-src 'self'; style-src 'self'; "
        "connect-src 'self'; img-src 'self' data:; font-src 'self'; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


def _error(e: ClientError) -> HTTPException:
    err = e.response.get("Error", {})
    code = err.get("Code", "Error")
    status = {"ValidationException": 400, "ResourceNotFoundException": 404,
              "ThrottlingException": 429, "AccessDeniedException": 403}.get(code, 502)
    logger.warning("Ops Agent API error: %s %s", code, err.get("Message", ""))
    return HTTPException(status, f"{code}: {err.get('Message', '')}")


# ------------------------------------------------------------------ pages
WEB_DIST = os.path.realpath(os.path.join(HERE, "web", "dist"))


def _dist_file(relative: str) -> Optional[str]:
    """Resolve a path inside web/dist, or None if it escapes the directory or is missing."""
    candidate = os.path.realpath(os.path.join(WEB_DIST, relative))
    if os.path.commonpath([WEB_DIST, candidate]) != WEB_DIST:
        return None
    return candidate if os.path.isfile(candidate) else None


@app.get("/")
async def index(request: Request, token: Optional[str] = None):
    if not _host_ok(request.headers.get("host", "")):
        raise HTTPException(403, "Bad Host header")
    if token is not None:  # first visit: trade the one-time URL token for a cookie
        if not _token_ok(token):
            raise HTTPException(401, "Invalid token")
        resp = RedirectResponse("/", status_code=303)
        resp.set_cookie(COOKIE, token, httponly=True, samesite="strict", path="/")
        return resp
    if not _token_ok(request.cookies.get(COOKIE)):
        raise HTTPException(401, "Open the URL printed by run.py (it contains ?token=...)")
    index_file = _dist_file("index.html")
    if not index_file:
        raise HTTPException(503, "Frontend not built. Run: cd web && npm install && npm run build")
    return FileResponse(index_file)


# ------------------------------------------------------------------ API
class SendBody(BaseModel):
    content: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)
    approval: Optional[Dict[str, str]] = None  # {"toolUseId","interruptId","approvalId","action"}


class ArchiveBody(BaseModel):
    archived: bool = True


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/status", dependencies=[Depends(guard)])
async def status():
    try:
        space = agent_space_id()
    except HTTPException as e:
        return {"configured": False, "detail": e.detail, "region": REGION}
    return {"configured": True, "agentSpaceId": space, "region": REGION}


@app.get("/api/chats", dependencies=[Depends(guard)])
async def list_chats(archived: bool = False):
    try:
        resp = ops_client().list_chats(
            agentSpaceId=agent_space_id(),
            userId=caller_user_id(),
            archiveStatus="ARCHIVED" if archived else "ACTIVE",
            maxResults=20,  # the API allows 1-20 per page
        )
    except ClientError as e:
        raise _error(e)
    return {"chats": resp.get("executions", [])}


@app.post("/api/chats", dependencies=[Depends(guard)])
async def create_chat():
    try:
        resp = ops_client().create_chat(
            agentSpaceId=agent_space_id(), userId=caller_user_id(), userType="IAM"
        )
    except ClientError as e:
        raise _error(e)
    return {"executionId": resp["executionId"], "createdAt": resp["createdAt"]}


@app.patch("/api/chats/{execution_id}", dependencies=[Depends(guard)])
async def archive_chat(execution_id: str, body: ArchiveBody):
    try:
        resp = ops_client().update_chat(
            agentSpaceId=agent_space_id(),
            executionId=execution_id,
            archiveStatus="ARCHIVED" if body.archived else "ACTIVE",
        )
    except ClientError as e:
        raise _error(e)
    return {"executionId": resp["executionId"], "archiveStatus": resp["archiveStatus"]}


@app.get("/api/chats/{execution_id}/history", dependencies=[Depends(guard)])
async def chat_history(execution_id: str):
    """Journal records of a chat. The record 'content' schema is not documented in the
    API model, so it is returned as-is for the UI to display best-effort."""
    try:
        resp = ops_client().list_journal_records(
            agentSpaceId=agent_space_id(), executionId=execution_id, limit=100, order="ASC"
        )
    except ClientError as e:
        raise _error(e)
    return {"records": resp.get("records", [])}


def _stream(execution_id: str, body: SendBody) -> Iterator[str]:
    """Relay the Ops Agent event stream as server-sent events."""
    kwargs: Dict[str, Any] = dict(
        agentSpaceId=agent_space_id(),
        executionId=execution_id,
        content=body.content,
        userId=caller_user_id(),
    )
    if body.approval:
        allowed = {k: v for k, v in body.approval.items()
                   if k in ("toolUseId", "interruptId", "approvalId", "buttonText", "action")}
        if allowed.get("action") not in ("APPROVED", "REJECTED"):
            yield _sse("error", {"message": "approval.action must be APPROVED or REJECTED"})
            return
        kwargs["context"] = {"approvalAction": allowed}
    try:
        resp = ops_client().send_message(**kwargs)
        for event in resp["events"]:
            # Each item is {"<eventName>": {...}}; the name tells the UI what to do.
            for name, payload in event.items():
                yield _sse(name, payload)
    except ClientError as e:
        err = e.response.get("Error", {})
        yield _sse("error", {"code": err.get("Code"), "message": err.get("Message", "")})
    except Exception as e:  # keep the stream well-formed for the browser
        logger.exception("stream failed")
        yield _sse("error", {"message": f"{type(e).__name__}"})
    yield _sse("done", {})


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


@app.post("/api/chats/{execution_id}/send", dependencies=[Depends(guard)])
def send(execution_id: str, body: SendBody):
    return StreamingResponse(
        _stream(execution_id, body),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@app.exception_handler(HTTPException)
async def http_exc(request: Request, exc: HTTPException):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)


# Keep this LAST: a catch-all path route registered earlier would shadow the /api routes.
@app.get("/{asset_path:path}")
async def web_asset(asset_path: str, request: Request):
    """Built UI files (hashed JS/CSS in /assets, favicon). API paths never reach here."""
    if asset_path.startswith("api/"):
        raise HTTPException(404)
    await guard(request)
    found = _dist_file(asset_path)
    if not found:
        raise HTTPException(404)
    return FileResponse(found)
