"""Real outbound calls: Gemini or Groq for the three agents, n8n for automation."""
import json
import os

import httpx

LLM_TIMEOUT = httpx.Timeout(90, connect=10)
N8N_TIMEOUT = httpx.Timeout(30, connect=10)

SCRIPT_SHAPE = (
    'Reply with one JSON object only, with keys: "title" (string), "hook" (string), '
    '"scenes" (array of {"visual": string, "voiceover": string}), "caption" (string), '
    '"hashtags" (array of strings).'
)


class AgentError(Exception):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def env(name: str) -> str:
    return os.getenv(name, "").strip()


def llm_provider() -> str | None:
    if env("GEMINI_API_KEY"):
        return "gemini"
    return "groq" if env("GROQ_API_KEY") else None


def _post(service: str, url: str, timeout: httpx.Timeout, **kwargs) -> httpx.Response:
    # Messages never include the URL: a webhook URL is itself a secret.
    try:
        response = httpx.post(url, timeout=timeout, **kwargs)
    except httpx.TimeoutException:
        raise AgentError(f"{service} timed out", 504)
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        raise AgentError(f"{service} request failed: {type(exc).__name__}")
    if not response.is_success:
        raise AgentError(f"{service} returned HTTP {response.status_code}: {response.text[:500]}")
    return response


def call_llm(prompt: str, *, as_json: bool = False, web_search: bool = False) -> dict:
    provider = llm_provider()
    if not provider:
        raise AgentError("Set GEMINI_API_KEY or GROQ_API_KEY on the backend", 503)

    if provider == "gemini":
        model = env("GEMINI_MODEL") or "gemini-3.8-flash"
        payload: dict = {"contents": [{"parts": [{"text": prompt}]}]}
        if web_search:
            payload["tools"] = [{"google_search": {}}]
        if as_json:
            payload["generationConfig"] = {"responseMimeType": "application/json"}
        response = _post(
            "Gemini",
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            LLM_TIMEOUT,
            headers={"x-goog-api-key": env("GEMINI_API_KEY")},
            json=payload,
        )
        try:
            candidate = response.json()["candidates"][0]
            text = "".join(p.get("text", "") for p in candidate["content"]["parts"] if not p.get("thought"))
            chunks = candidate.get("groundingMetadata", {}).get("groundingChunks", [])
            sources = [c["web"] for c in chunks if "web" in c]
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            raise AgentError(f"Gemini returned no usable text: {response.text[:500]}")
    else:
        model = env("GROQ_MODEL") or "openai/gpt-oss-120b"
        payload = {"model": model, "messages": [{"role": "user", "content": prompt}]}
        if as_json:
            payload["response_format"] = {"type": "json_object"}
        response = _post(
            "Groq",
            "https://api.groq.com/openai/v1/chat/completions",
            LLM_TIMEOUT,
            headers={"Authorization": f"Bearer {env('GROQ_API_KEY')}"},
            json=payload,
        )
        try:
            text = response.json()["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError):
            raise AgentError(f"Groq returned no usable text: {response.text[:500]}")
        sources = []

    if not text or not text.strip():
        raise AgentError(f"{provider} returned an empty response")
    return {"provider": provider, "model": model, "text": text, "sources": sources}


def parse_script(text: str) -> dict:
    try:
        script = json.loads(text)
    except ValueError:
        raise AgentError("The model did not return valid JSON")
    if not (
        isinstance(script, dict)
        and isinstance(script.get("title"), str)
        and script["title"].strip()
        and isinstance(script.get("scenes"), list)
        and script["scenes"]
    ):
        raise AgentError("The model's JSON is missing a title or scenes")
    return script


def trend_research(topic: str, platform: str) -> dict:
    searched = llm_provider() == "gemini"
    result = call_llm(
        f"Research current content trends about: {topic}\nTarget platform: {platform}\n"
        "List up to 6 trends, each with why it matters and one content angle. "
        "Do not invent statistics.",
        web_search=searched,
    )
    # Only claim live data when the search actually returned sources.
    result["live_web"] = bool(result["sources"])
    return result


def content_script(topic: str, platform: str) -> dict:
    result = call_llm(f"Write a {platform} content script about: {topic}\n{SCRIPT_SHAPE}", as_json=True)
    result["script"] = parse_script(result.pop("text"))
    return result


def optimization(platform: str, script: dict, goal: str) -> dict:
    result = call_llm(
        f"Improve this {platform} content script. Goal: {goal or 'stronger hook and retention'}.\n"
        f"Script:\n{json.dumps(script)}\n{SCRIPT_SHAPE} "
        'Also include "changes" (array of strings saying what you changed and why).',
        as_json=True,
    )
    result["script"] = parse_script(result.pop("text"))
    return result


def send_to_n8n(body: dict) -> dict:
    url = env("N8N_WEBHOOK_URL")
    if not url:
        raise AgentError("Set N8N_WEBHOOK_URL on the backend", 503)
    response = _post("n8n webhook", url, N8N_TIMEOUT, json=body)
    return {"http_status": response.status_code, "response": response.text[:2000]}
