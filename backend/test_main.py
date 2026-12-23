"""Run: python test_main.py  (set TEST_DATABASE_URL to test against Postgres; its tables are dropped)."""
import os
import tempfile

os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tempfile.mkdtemp()}/test.db"
for key in ("GEMINI_API_KEY", "GROQ_API_KEY", "N8N_WEBHOOK_URL"):
    os.environ[key] = ""
os.environ["API_ACCESS_TOKEN"] = "t"

import json

import httpx
from fastapi.testclient import TestClient

import agents
import db
import main

SCRIPT = {"title": "T", "hook": "H", "scenes": [{"visual": "v", "voiceover": "o"}], "caption": "c", "hashtags": []}
AUTH = {"Authorization": "Bearer t"}
db.Base.metadata.drop_all(db.engine)


def reply(status, payload):
    return lambda url, **kw: httpx.Response(status, json=payload, request=httpx.Request("POST", url))


real_post = httpx.post
with TestClient(main.app) as client:
    def run(agent, **body):
        return client.post(f"/api/agents/{agent}/run", json=body, headers=AUTH)

    assert client.get("/health").json() == {"status": "ok", "database": "connected"}
    assert client.get("/api/runs").status_code == 401
    assert client.get("/api/runs", headers=AUTH).json() == []
    assert client.get("/api/dashboard/stats", headers=AUTH).json()["success_rate"] is None
    assert run("nope", topic="x").status_code == 404
    assert run("content-script").status_code == 422
    assert run("optimization", content_item_id=999).status_code == 404

    missing = run("content-script", topic="x")
    assert missing.status_code == 503 and missing.json()["run"]["status"] == "error"

    os.environ["GROQ_API_KEY"] = "k"
    agents.httpx.post = reply(429, {"error": "rate limited"})
    assert run("content-script", topic="x").status_code == 502
    agents.httpx.post = reply(200, {"choices": [{"message": {"content": "not json"}}]})
    assert run("content-script", topic="x").status_code == 502
    agents.httpx.post = reply(200, {"choices": [{"message": {"content": json.dumps(SCRIPT)}}]})
    made = run("content-script", topic="x").json()
    item_id = made["output_result"]["content_item_id"]
    assert made["status"] == "success" and made["latency_ms"] >= 0
    assert run("optimization", content_item_id=item_id).status_code == 200
    assert run("trend-research", topic="x").json()["output_result"]["live_web"] is False

    os.environ["N8N_WEBHOOK_URL"] = "https://n8n.invalid/secret-path"

    def timeout(url, **kw):
        raise httpx.ConnectTimeout("boom")

    agents.httpx.post = timeout
    timed_out = run("n8n-publish", content_item_id=item_id)
    assert timed_out.status_code == 504 and "secret-path" not in timed_out.text
    agents.httpx.post = reply(200, {"ok": True})
    assert run("n8n-publish", content_item_id=item_id).status_code == 200
    agents.httpx.post = real_post

    items = client.get("/api/content", headers=AUTH).json()
    assert len(items) == 2 and items[-1]["status"] == "sent"
    totals = client.get("/api/dashboard/stats", headers=AUTH).json()
    assert (totals["total_runs"], totals["successful_runs"], totals["failed_runs"]) == (8, 4, 4), totals
    assert totals["success_rate"] == 50.0 and totals["content_items"] == 2

    preflight = client.options("/api/runs", headers={"Origin": "https://frontend-livc.vercel.app", "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "authorization"})
    assert preflight.headers["access-control-allow-origin"] == "https://frontend-livc.vercel.app"

print("OK", db.engine.dialect.name, db.engine.dialect.driver)
