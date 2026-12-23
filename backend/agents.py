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
    return response


def _gemini_models() -> list[str]:
    configured = (env("GEMINI_MODEL") or "").removeprefix("models/")
    candidates = [
        configured,
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash-lite",
    ]
    seen: list[str] = []
    for m in candidates:
        if m and m not in seen:
            seen.append(m)
    return seen


def _groq_models() -> list[str]:
    configured = env("GROQ_MODEL")
    candidates = [
        configured,
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
    ]
    seen: list[str] = []
    for m in candidates:
        if m and m not in seen:
            seen.append(m)
    return seen


def _call_gemini(prompt: str, *, as_json: bool, web_search: bool, errors: list[str]) -> dict | None:
    api_key = env("GEMINI_API_KEY")
    if not api_key:
        return None

    for model in _gemini_models():
        search_modes = [True, False] if web_search else [False]
        for use_search in search_modes:
            payload: dict = {"contents": [{"parts": [{"text": prompt}]}]}
            if use_search:
                payload["tools"] = [{"google_search": {}}]
            if as_json:
                payload["generationConfig"] = {"responseMimeType": "application/json"}

            response = _post(
                "Gemini",
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                LLM_TIMEOUT,
                headers={"x-goog-api-key": api_key},
                json=payload,
            )
            if response.status_code in (400, 404, 429, 500, 503):
                errors.append(f"gemini/{model}(search={use_search}): HTTP {response.status_code}")
                continue
            if not response.is_success:
                raise AgentError(f"Gemini returned HTTP {response.status_code}: {response.text[:500]}")

            try:
                data = response.json()
                candidate = data["candidates"][0]
                text = "".join(
                    p.get("text", "") for p in candidate["content"]["parts"] if not p.get("thought")
                )
                chunks = candidate.get("groundingMetadata", {}).get("groundingChunks", [])
                sources = [c["web"] for c in chunks if "web" in c]
            except (KeyError, IndexError, TypeError, ValueError, AttributeError):
                errors.append(f"gemini/{model}(search={use_search}): unusable response")
                continue

            if text and text.strip():
                return {"provider": "gemini", "model": model, "text": text, "sources": sources}
            errors.append(f"gemini/{model}(search={use_search}): empty response")
    return None


def _call_groq(prompt: str, *, as_json: bool, errors: list[str]) -> dict | None:
    api_key = env("GROQ_API_KEY")
    if not api_key:
        return None

    for model in _groq_models():
        payload: dict = {"model": model, "messages": [{"role": "user", "content": prompt}]}
        if as_json:
            payload["response_format"] = {"type": "json_object"}

        response = _post(
            "Groq",
            "https://api.groq.com/openai/v1/chat/completions",
            LLM_TIMEOUT,
            headers={"Authorization": f"Bearer {api_key}"},
            json=payload,
        )
        if response.status_code in (400, 404, 429, 500, 503):
            errors.append(f"groq/{model}: HTTP {response.status_code}")
            continue
        if not response.is_success:
            raise AgentError(f"Groq returned HTTP {response.status_code}: {response.text[:500]}")

        try:
            text = response.json()["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError):
            errors.append(f"groq/{model}: unusable response")
            continue

        if text and text.strip():
            return {"provider": "groq", "model": model, "text": text, "sources": []}
        errors.append(f"groq/{model}: empty response")
    return None


def call_llm(prompt: str, *, as_json: bool = False, web_search: bool = False) -> dict:
    if not llm_provider():
        raise AgentError("Set GEMINI_API_KEY or GROQ_API_KEY on the backend", 503)

    errors: list[str] = []
    gemini_result = _call_gemini(prompt, as_json=as_json, web_search=web_search, errors=errors)
    if gemini_result is not None:
        return gemini_result

    groq_result = _call_groq(prompt, as_json=as_json, errors=errors)
    if groq_result is not None:
        return groq_result

    raise AgentError("All LLM providers failed: " + " | ".join(errors[-6:]), 502)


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


def content_script(topic: str, platform: str, *, hook_max_words: int | None = None) -> dict:
    hook_guidance = f"The hook must be non-empty and no more than {hook_max_words} words.\n" if hook_max_words else ""
    result = call_llm(
        f"Create a short-form video script about: {topic}\nTarget platform: {platform}\n"
        f"{hook_guidance}"
        f"{SCRIPT_SHAPE}",
        as_json=True,
    )
    script = parse_script(result["text"])
    result["script"] = script
    return result


def optimization(platform: str, script_json: str, topic: str) -> dict:
    result = call_llm(
        f"Optimize this {platform} script for retention, hook strength, and engagement.\n"
        f"Topic: {topic}\nCurrent script JSON: {script_json}\n{SCRIPT_SHAPE}",
        as_json=True,
    )
    script = parse_script(result["text"])
    result["script"] = script
    return result


def send_to_n8n(payload: dict) -> dict:
    webhook_url = env("N8N_WEBHOOK_URL")
    if not webhook_url:
        raise AgentError("Set N8N_WEBHOOK_URL on the backend to publish", 503)
    response = _post("n8n", webhook_url, N8N_TIMEOUT, json=payload)
    if not response.is_success:
        raise AgentError(f"n8n returned HTTP {response.status_code}: {response.text[:500]}")
    try:
        body = response.json()
    except ValueError:
        body = {"raw": response.text[:500]}
    return {"status": "sent", "http_status": response.status_code, "response": body}


def send_to_activepieces(payload: dict, webhook_url: str) -> dict:
    response = _post("Activepieces webhook", webhook_url, N8N_TIMEOUT, json=payload)
    if not response.is_success:
        raise AgentError(f"Activepieces webhook returned HTTP {response.status_code}: {response.text[:500]}")
    try:
        return response.json()
    except ValueError:
        return {"raw": response.text[:2000]}
