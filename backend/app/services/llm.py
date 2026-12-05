"""The only module that talks to an LLM (CLAUDE.md section 8).

generate(prompt_name, schema, text) -> validated Pydantic object.
- Prompts are versioned files in services/prompts/<name>.<version>.md; PROMPT_VERSIONS picks the version.
- The output is constrained to `schema` (JSON schema) and validated; invalid output is retried once.
- Provider is chosen by LLM_PROVIDER, so switching models is a .env change:
    ollama        local models (free, for testing), base URL http://localhost:11434
    openai_compat OpenAI, Groq, OpenRouter, ... (anything with /chat/completions), base URL incl. /v1
"""
import json
import time
from pathlib import Path
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings, get_settings

PROMPT_DIR = Path(__file__).parent / "prompts"
# Output budget per prompt (tokens, including the model's reasoning). Smaller = cheaper and
# lighter on per-minute token limits. Prompts not listed use LLM_MAX_OUTPUT_TOKENS.
MAX_OUTPUT_TOKENS = {"extract_job": 3000, "match_skills": 3000, "tailor_resume": 4000, "referral_message": 1500}

PROMPT_VERSIONS = {
    "parse_resume": "v3",
    "extract_job": "v3",
    "match_skills": "v2",
    "tailor_resume": "v3",
    "referral_message": "v1",
}

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """The model could not produce valid output (after one retry) or the provider failed.

    `retryable`: a temporary provider problem (rate limit, outage, timeout); the job queue may try again later.
    """

    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


MAX_INLINE_WAIT = 20  # seconds: wait out a short rate limit instead of failing


def _retry_after(res: httpx.Response) -> float | None:
    try:
        return float(res.headers.get("retry-after", ""))
    except ValueError:
        return None


def load_prompt(name: str) -> tuple[str, str]:
    version = PROMPT_VERSIONS[name]
    return version, (PROMPT_DIR / f"{name}.{version}.md").read_text(encoding="utf-8")


def _inline_refs(schema: dict) -> dict:
    """Flatten $ref/$defs (small local models handle flat schemas better) and require every field."""
    defs = schema.get("$defs", {})

    def walk(node):
        if isinstance(node, dict):
            if "$ref" in node:
                return walk(defs[node["$ref"].split("/")[-1]])
            # Drop "$defs" and Pydantic's "title" labels (strings), but never a property named "title".
            out = {k: walk(v) for k, v in node.items()
                   if k != "$defs" and not (k == "title" and isinstance(v, str))}
            if isinstance(out.get("properties"), dict):
                # Make the model emit every field (null when absent) instead of silently skipping it.
                # Pydantic defaults still apply when validating.
                out["required"] = list(out["properties"])
            return out
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    return walk(schema)


def _strict_schema(node):
    """OpenAI-style strict mode (OpenAI, Groq): no extra keys, nullable as type lists, no defaults."""
    if isinstance(node, list):
        return [_strict_schema(v) for v in node]
    if not isinstance(node, dict):
        return node
    node = {k: _strict_schema(v) for k, v in node.items() if k != "default"}
    variants = node.get("anyOf")
    if variants and len(variants) == 2 and {"type": "null"} in variants:
        other = next(v for v in variants if v != {"type": "null"})
        if isinstance(other.get("type"), str) and other["type"] not in ("object", "array"):
            node.pop("anyOf")
            node.update({**other, "type": [other["type"], "null"]})
    if node.get("type") == "object" or "properties" in node:
        node["additionalProperties"] = False
    return node


def _call_ollama(s: Settings, system: str, user: str, schema: dict, client: httpx.Client) -> str:
    res = client.post(f"{s.llm_base_url.rstrip('/')}/api/chat", json={
        "model": s.llm_model,
        "stream": False,
        "think": False,
        "format": schema,
        "options": {"temperature": 0, "num_ctx": 8192, "num_predict": s.llm_max_output_tokens},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    })
    res.raise_for_status()
    return res.json()["message"]["content"]


def _call_openai_compat(s: Settings, system: str, user: str, schema: dict, client: httpx.Client) -> str:
    res = client.post(
        f"{s.llm_base_url.rstrip('/')}/chat/completions",
        headers={"Authorization": f"Bearer {s.llm_api_key}"},
        json={
            "model": s.llm_model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": 0,
            "max_completion_tokens": s.llm_max_output_tokens,
            **({"reasoning_effort": s.llm_reasoning_effort} if s.llm_reasoning_effort else {}),
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "output", "strict": True,
                                                "schema": _strict_schema(schema)}},
        },
    )
    res.raise_for_status()
    return res.json()["choices"][0]["message"]["content"]


def _error_code(res: httpx.Response) -> str:
    try:
        return str(res.json().get("error", {}).get("code", ""))
    except ValueError:
        return ""


PROVIDERS = {"ollama": _call_ollama, "openai_compat": _call_openai_compat}


def generate(prompt_name: str, schema: type[T], text: str, *,
             settings: Settings | None = None, transport: httpx.BaseTransport | None = None) -> T:
    s = settings or get_settings()
    call = PROVIDERS.get(s.llm_provider)
    if call is None:
        raise LLMError(f"Unknown LLM_PROVIDER {s.llm_provider!r}")
    _, system = load_prompt(prompt_name)
    if prompt_name in MAX_OUTPUT_TOKENS:
        s = s.model_copy(update={"llm_max_output_tokens": min(s.llm_max_output_tokens, MAX_OUTPUT_TOKENS[prompt_name])})
    json_schema = _inline_refs(schema.model_json_schema())

    last_error = ""
    with httpx.Client(timeout=s.llm_timeout_seconds, transport=transport) as client:
        for attempt in range(2):  # one retry on invalid output or a short rate limit
            try:
                raw = call(s, system, text, json_schema, client)
            except httpx.HTTPStatusError as e:
                # Provider-side JSON failures (e.g. output cut off) are worth one retry; auth/rate errors are not.
                code = _error_code(e.response)
                last_error = f"HTTP {e.response.status_code} {code}"
                status = e.response.status_code
                if status == 400 and code == "json_validate_failed":
                    continue
                if status == 429 or status >= 500:
                    wait = _retry_after(e.response)
                    if attempt == 0 and status == 429 and wait is not None and wait <= MAX_INLINE_WAIT:
                        time.sleep(wait)
                        continue
                    raise LLMError(f"AI provider busy ({last_error})", retryable=True) from e
                raise LLMError(f"AI provider request failed ({last_error})") from e
            except httpx.HTTPError as e:
                raise LLMError(f"AI provider request failed ({type(e).__name__})", retryable=True) from e
            try:
                return schema.model_validate(json.loads(raw))
            except json.JSONDecodeError:
                last_error = "output was not JSON"
            except ValidationError as e:
                # Field locations and messages only: never the values, which contain resume text.
                problems = [f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors(include_input=False)]
                last_error = f"{len(problems)} invalid field(s): {'; '.join(problems[:5])}"
    raise LLMError(f"AI returned invalid output twice. {last_error}", retryable="429" in last_error)
