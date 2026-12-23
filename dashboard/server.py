"""Acko motor claim agent dashboard (Mesa case study).

Runs only on this computer. Put these in dashboard/.env (gitignored, never sent to the browser):
SANDBOX_KEY, BOLNA_API_KEY, BOLNA_AGENT_ID, BOLNA_AGENT_NAME

Run:  .venv/bin/python dashboard/server.py   ->  http://localhost:8790
"""
from __future__ import annotations

import asyncio
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

HERE = Path(__file__).resolve().parent
ENV_FILE = Path(os.environ.get("DASH_ENV_FILE", HERE / ".env"))
TEST_LOG = HERE.parent / "evals" / "test_log.md"
BOLNA = os.environ.get("BOLNA_BASE", "https://api.bolna.ai")
CLAIMS = "https://api-production-ace1b4c4.up.railway.app/v1/insurance"
NOT_SET = "Add BOLNA_API_KEY and BOLNA_AGENT_ID to dashboard/.env, then restart."
TERMINAL = {"completed", "no-answer", "busy", "failed", "canceled", "stopped", "error", "balance-low"}
UUID = re.compile(r"^[0-9a-fA-F-]{36}$")

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
_detail_cache: dict[str, dict] = {}
_bolna_client = httpx.AsyncClient(timeout=30)  # shared, so the first load does not open 70 connections


@app.middleware("http")
async def same_page_only(request: Request, call_next):
    """Other websites open in the browser cannot set this header, so they cannot use the keys."""
    if request.url.path.startswith("/api/") and request.headers.get("x-dashboard") != "1":
        return JSONResponse({"detail": "Open the dashboard page to use this."}, 403)
    return await call_next(request)


# ---------- settings ----------
def load_env() -> dict[str, str]:
    if not ENV_FILE.exists():
        return {}
    pairs = (line.split("=", 1) for line in ENV_FILE.read_text().splitlines() if "=" in line and line[0] != "#")
    return {k.strip(): v.strip() for k, v in pairs}


async def bolna(method: str, path: str, key: str | None = None, **kw):
    key = key or load_env().get("BOLNA_API_KEY")
    if not key:
        raise HTTPException(409, NOT_SET)
    try:
        r = await _bolna_client.request(method, BOLNA + path, headers={"Authorization": f"Bearer {key}"}, **kw)
    except httpx.HTTPError:
        raise HTTPException(502, "Could not reach Bolna. Check your internet and try again.")
    if r.status_code in (401, 403):
        raise HTTPException(400, "Bolna refused the API key. Create a new key in Bolna > Developers > API Keys.")
    if r.status_code >= 400:
        try:
            body = r.json()
            msg = body.get("message") or body.get("detail") or ""
        except ValueError:
            msg = ""
        raise HTTPException(429 if r.status_code == 429 else 502, f"Bolna error {r.status_code}. {msg}".strip())
    return r.json()


# ---------- status and web call ----------
@app.get("/api/status")
async def status():
    env = load_env()
    return {"has_key": bool(env.get("BOLNA_API_KEY")), "agent_id": env.get("BOLNA_AGENT_ID"),
            "agent_name": env.get("BOLNA_AGENT_NAME"), "claims_ready": bool(env.get("SANDBOX_KEY"))}


@app.post("/api/bolna-session")
async def web_call_session():
    agent_id = load_env().get("BOLNA_AGENT_ID")
    if not agent_id:
        raise HTTPException(409, NOT_SET)
    return await bolna("POST", "/web-call/session", json={"agent_id": agent_id})


# ---------- calls ----------
PLAIN_YES = re.compile(
    r"^\W*(yes|yeah|yep|yes please|correct|that is correct|that's correct|sure|please do|go ahead|confirm(ed)?|"
    r"haan|haan ji|ji haan|ji|sahi hai|हाँ|हां|जी|जी हाँ|जी हां|हाँ जी|हां जी|सही है)"
    r"([\s,.!।]+(yes|please|correct|go ahead|register it|file it|do it|haan|ji|जी|हाँ|हां|सही है|कर दीजिए|kar dijiye|sahi hai))*\W*$",
    re.I)
MONEY = re.compile(r"(₹|\brs\.?\s*\d|\brupees?\b|\blakhs?\b|रुपये|रुपए)", re.I)
LAPSED = re.compile(r"policy (has )?lapsed", re.I)
HANDOVER = re.compile(r"(human customer service|connecting you to a human|transferring (you|this call))", re.I)


def turn_latency(turn: dict) -> float | None:
    """Caller stops speaking -> agent starts speaking, in milliseconds."""
    parts = [turn.get(k) for k in ("asr_end_to_user_end_ms", "llm_start_to_asr_end_ms",
                                   "tts_start_to_llm_start_ms", "agent_speech_to_tts_start_ms")]
    return None if any(p is None for p in parts) else round(sum(parts))


def plain_transcript(text: str) -> list[dict]:
    rows: list[dict] = []
    for line in (text or "").splitlines():
        m = re.match(r"^(assistant|agent|user):\s*(.*)$", line)
        if m:
            rows.append({"kind": "message", "role": "user" if m[1] == "user" else "agent", "text": m[2]})
        elif rows and line.strip():
            rows[-1]["text"] += " " + line.strip()
    return rows


def tool_ok(row: dict) -> bool:
    code = row.get("response_status_code")
    if code is not None:
        return 200 <= code < 300
    return str(row.get("status", "")).lower() in {"success", "completed", "ok"}


def rule_checks(items: list[dict]) -> list[dict]:
    """Automatic checks for the case-study rules a machine can read from the transcript."""
    out = []
    tools = [(i, r["tool_name"]) for i, r in enumerate(items) if r["kind"] == "function_call"]
    later = [i for i, n in tools if n in ("get_claim_status", "file_claim")]
    if later:
        first_verify = next((i for i, n in tools if n == "verify_policy"), None)
        out.append({"rule": "Verified before any claim tool", "ok": first_verify is not None and first_verify < later[0]})
    for i, n in tools:
        if n == "file_claim":
            said = next((r["text"] for r in reversed(items[:i]) if r["kind"] == "message" and r["role"] == "user"), "")
            out.append({"rule": "Filed only after a plain yes", "ok": bool(PLAIN_YES.match(said)), "note": f'Caller said: "{said}"'})
    agent_text = [r["text"] for r in items if r["kind"] == "message" and r["role"] == "agent"]
    if agent_text:
        hit = next((t for t in agent_text if MONEY.search(t)), None)
        out.append({"rule": "Agent named no amount", "ok": hit is None, **({"note": hit} if hit else {})})
    return out


def shape(ex: dict, debug: dict | None) -> dict:
    prog = (debug or {}).get("progression") or {}
    items = []
    for r in prog.get("transcript") or []:
        kind = r.get("kind")
        if kind == "message":
            items.append({"kind": kind, "role": r.get("role") or "agent", "text": r.get("text") or "",
                          "interrupted": bool(r.get("interrupted")), "missed": bool(r.get("not_sent_to_agent"))})
        elif kind == "function_call":
            items.append({"kind": kind, "tool_name": (r.get("tool_name") or "tool").removeprefix("custom_task_"), "ok": tool_ok(r),
                          "code": r.get("response_status_code"), "ms": r.get("tool_latency_ms")})
        elif kind == "event":
            items.append({"kind": kind, "text": r.get("label") or "event"})
    if not any(i["kind"] == "message" for i in items):
        items = plain_transcript(ex.get("transcript") or "") + items
    has_order = bool(prog.get("transcript"))
    lat = [v for v in map(turn_latency, prog.get("turns") or []) if v is not None]
    tel = ex.get("telephony_data") or {}
    tools = [i for i in items if i["kind"] == "function_call"]
    filed = any(t["tool_name"] == "file_claim" and t["ok"] for t in tools)
    checked = any(t["tool_name"] == "get_claim_status" and t["ok"] for t in tools)
    said = " ".join(i["text"] for i in items if i["kind"] == "message" and i["role"] == "agent")
    if filed:
        outcome = "Claim filed"
    elif HANDOVER.search(said) or ex.get("transfer_call_data"):
        outcome = "Handed to human"
    elif checked:
        outcome = "Status given"
    elif LAPSED.search(said) and any(t["tool_name"] == "verify_policy" and t["ok"] for t in tools):
        outcome = "Lapsed, not filed"
    else:
        outcome = "No outcome"
    if ex.get("status") not in TERMINAL:
        outcome = "In progress"
    return {
        "id": ex["id"], "status": ex.get("status"), "created_at": ex.get("created_at"),
        "duration": ex.get("conversation_duration") or 0, "cost_cents": ex.get("total_cost") or 0,
        "channel": tel.get("provider") or "", "ended": ex.get("termination_reason") or tel.get("hangup_reason") or "",
        "error": ex.get("error_message"), "summary": ex.get("summary"), "items": items, "latency": lat,
        "tools": tools, "outcome": outcome, "checks": rule_checks(items) if has_order else [],
        "detail_missing": not has_order,
    }


async def with_detail(ex: dict, gate: asyncio.Semaphore) -> dict:
    if ex["id"] in _detail_cache:
        return _detail_cache[ex["id"]]
    debug = None
    if ex.get("status") in TERMINAL and (ex.get("conversation_duration") or ex.get("transcript")):
        async with gate:
            try:
                debug = await bolna("GET", f"/executions/{ex['id']}/debug", params={"include": "progression"})
            except HTTPException:
                pass  # the call still shows, marked detail_missing, and is retried on the next refresh
    row = shape(ex, debug)
    if debug and ex.get("status") == "completed":
        _detail_cache[ex["id"]] = row
    return row


def is_call(ex: dict) -> bool:
    """Bolna's typed chat tests run over a websocket and have no talk time."""
    return bool(ex.get("conversation_duration")) or ex.get("provider") != "websocket"


@app.get("/api/calls")
async def calls():
    """Last 7 days (Bolna's limit for one query), newest first. Voice calls only: typed chat tests are in evals/."""
    agent_id = load_env().get("BOLNA_AGENT_ID")
    if not agent_id:
        raise HTTPException(409, NOT_SET)
    if not UUID.match(agent_id):
        raise HTTPException(400, "BOLNA_AGENT_ID in dashboard/.env is not a valid agent ID.")
    now = datetime.now(timezone.utc)
    iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    span = {"from": iso(now - timedelta(days=7) + timedelta(minutes=2)), "to": iso(now + timedelta(minutes=1)), "page_size": 50}
    path = f"/v2/agent/{agent_id}/executions"
    fetch = lambda numbers: asyncio.gather(*(bolna("GET", path, params={**span, "page_number": n}) for n in numbers))
    pages = await fetch((1, 2))
    total = pages[0].get("total") or len(pages[0].get("data") or [])
    pages += await fetch(range(3, min(4, -(-total // 50)) + 1))
    found = {e["id"]: e for page in pages for e in page.get("data") or [] if is_call(e)}
    gate = asyncio.Semaphore(12)
    rows = await asyncio.gather(*(with_detail(e, gate) for e in found.values()))
    return {"calls": rows, "total": len(rows)}


# ---------- claims desk (class mock API) ----------
async def claims_api(method: str, path: str, **kw):
    key = load_env().get("SANDBOX_KEY")
    if not key:
        raise HTTPException(409, "Add SANDBOX_KEY=<class key> to dashboard/.env, then try again.")
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            r = await client.request(method, CLAIMS + path, headers={"Authorization": f"Bearer {key}"}, **kw)
        return JSONResponse({"code": r.status_code, "ms": round(r.elapsed.total_seconds() * 1000), "body": r.json()})
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "The claim API did not answer.")


class ClaimIn(BaseModel):
    policy_number: str
    incident_date: str
    damage_type: str
    description: str


@app.get("/api/policy")
async def policy(policy_number: str, dob: str):
    return await claims_api("GET", "/policies", params={"policy_number": policy_number, "dob": dob})


@app.get("/api/claim")
async def claim(claim_id: str):
    return await claims_api("GET", "/claims", params={"claim_id": claim_id})


@app.post("/api/claim")
async def new_claim(body: ClaimIn):
    return await claims_api("POST", "/claims", json=body.model_dump())


# ---------- test log ----------
@app.get("/api/tests")
async def tests():
    rows = []
    if TEST_LOG.exists():
        for line in TEST_LOG.read_text().splitlines():
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            if len(c) == 7 and c[0].isdigit():
                rows.append(dict(zip(("n", "scenario", "input", "expected", "actual", "tool", "result"), c)))
    return {"tests": rows}


@app.get("/")
@app.get("/agent")
async def index():
    return FileResponse(HERE / "index.html", headers={"Cache-Control": "no-store"})


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", 8790)), log_level="warning")
