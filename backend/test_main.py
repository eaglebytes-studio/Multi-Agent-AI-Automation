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
from sqlalchemy import inspect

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
    columns = inspect(db.engine).get_columns("pipeline_runs")
    assert [column["name"] for column in columns] == [
        "id", "idempotency_key", "topic_hash", "platform", "hook_score", "video_url",
        "status", "external_post_id", "views_24h", "created_at",
    ]
    unique_columns = {
        name
        for constraint in inspect(db.engine).get_unique_constraints("pipeline_runs")
        for name in constraint["column_names"]
    }
    assert {"idempotency_key", "topic_hash"} <= unique_columns
    assert main._score_hook("Save 20% with this simple garden trick") == 100
    assert main._score_hook("Save 20 percent today by growing fresh herbs indoors in one small sunny kitchen garden") == 85
    assert main._score_hook("TBD") < 70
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

    pipeline_path = "/pipeline/run"
    disabled = client.post(pipeline_path, json={
        "topic": "Disabled pipeline topic", "platform": "Facebook", "idempotency_key": "disabled-1",
    }, headers=AUTH)
    assert disabled.status_code == 200
    disabled_body = disabled.json()
    assert disabled_body["status"] == "failed" and not disabled_body["webhook_dispatched"]
    duplicate = client.post(pipeline_path, json={
        "topic": "  DISABLED   pipeline topic ", "platform": "Facebook", "idempotency_key": "disabled-2",
    }, headers=AUTH).json()
    assert duplicate["deduplicated"] and duplicate["run_id"] == disabled_body["run_id"]
    assert client.post(pipeline_path, json={
        "topic": "Another topic", "platform": "Reels", "idempotency_key": "bad-platform",
    }, headers=AUTH).status_code == 422

    os.environ["ENABLE_IG"] = "true"
    os.environ["ACTIVEPIECES_WEBHOOK_URL"] = "https://pieces.invalid/hook"
    generated = {"title": "T", "hook": "Save 20% with this simple garden trick", "scenes": [{"visual": "v"}], "caption": "c", "hashtags": []}
    real_content_script = agents.content_script
    webhook_payloads = []
    agents.content_script = lambda topic, platform, **kwargs: {"script": generated}

    def webhook_reply(url, **kwargs):
        webhook_payloads.append(kwargs["json"])
        return httpx.Response(200, json={"status": "rendered", "video_url": "https://media.example/video.mp4"}, request=httpx.Request("POST", url))

    agents.httpx.post = webhook_reply
    result = client.post(pipeline_path, json={
        "topic": "Home gardening", "platform": "Instagram Reels", "idempotency_key": "garden-1",
    }, headers=AUTH).json()
    assert result["status"] == "rendered" and result["hook_score"] >= 70
    assert result["dry_run"] is True and result["webhook_dispatched"] is True
    assert webhook_payloads[0]["dry_run"] is True
    assert set(webhook_payloads[0]) == {
        "content_item_id", "idempotency_key", "topic_hash", "title", "platform", "status",
        "hook_score", "dry_run", "video_url", "external_post_id", "script",
    }
    assert client.post(pipeline_path, json={
        "topic": "home   gardening", "platform": "Instagram Reels", "idempotency_key": "garden-2",
    }, headers=AUTH).json()["deduplicated"] is True
    assert client.post(pipeline_path, json={
        "topic": "Different topic", "platform": "Instagram Reels", "idempotency_key": "garden-1",
    }, headers=AUTH).json()["deduplicated"] is True

    generated = {"title": "T", "hook": "TBD", "scenes": [{"visual": "v"}], "caption": "c", "hashtags": []}
    call_count = []
    agents.content_script = lambda topic, platform, **kwargs: (call_count.append(1) or {"script": generated})
    hook_failed = client.post(pipeline_path, json={
        "topic": "A topic with an unusable hook", "platform": "Instagram Reels",
        "idempotency_key": "hook-failed", "dry_run": False,
    }, headers=AUTH).json()
    assert hook_failed["status"] == "hook_failed" and hook_failed["hook_score"] < 70
    assert hook_failed["retries_used"] == 2 and len(call_count) == 3
    assert hook_failed["webhook_dispatched"] is True
    assert webhook_payloads[-1]["status"] == "hook_failed"

    agents.content_script = real_content_script
    agents.httpx.post = real_post
    os.environ["ACTIVEPIECES_WEBHOOK_URL"] = ""
    os.environ["ENABLE_IG"] = "false"

print("OK", db.engine.dialect.name, db.engine.dialect.driver)
