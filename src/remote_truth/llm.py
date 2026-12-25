"""Keyless OpenAI-compatible chat client (mlx_lm.server on a Mac, Ollama on the CI runner) with a
response cache keyed by (logical model, prompt hash, input). The cache file is committed, so CI
reuses answers for unchanged prompts and recomputes every answer when the prompt changes."""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
PROMPT_PATH = Path(os.environ.get("PROMPT_PATH", ROOT / "prompts" / "extract.md"))
CACHE_PATH = Path(os.environ.get("LLM_CACHE_PATH", ROOT / "data" / "llm_cache.jsonl"))

# both backends serve the same weights (Qwen2.5-7B-Instruct, 4-bit), so they share a cache namespace
LOGICAL_MODEL = os.environ.get("RT_LOGICAL_MODEL", "qwen2.5-7b-instruct-q4")


class LLMError(RuntimeError):
    pass


def parse_json_object(content: str) -> dict:
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        start, end = content.find("{"), content.rfind("}")
        if start < 0 or end <= start:
            raise
        data = json.loads(content[start:end + 1])
    if not isinstance(data, dict):
        raise json.JSONDecodeError("not an object", content, 0)
    return data


def prompt_text() -> str:
    return PROMPT_PATH.read_text()


def prompt_hash() -> str:
    return hashlib.sha256(prompt_text().encode()).hexdigest()[:12]


class Cache:
    def __init__(self, path: Path = CACHE_PATH):
        self.path = path
        self.d: dict[str, dict] = {}
        if path.exists():
            for line in path.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    self.d[r["key"]] = r

    @staticmethod
    def key(user: str) -> str:
        return hashlib.sha256(f"{LOGICAL_MODEL}|{prompt_hash()}|{user}".encode()).hexdigest()[:24]

    def get(self, user: str):
        return self.d.get(self.key(user))

    def put(self, user: str, rec: dict):
        rec = {"key": self.key(user), "prompt": prompt_hash(), "model": LOGICAL_MODEL, **rec}
        self.d[rec["key"]] = rec
        with self.path.open("a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


class Client:
    def __init__(self):
        self.base_url = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:8100/v1").rstrip("/")
        self.model = os.environ.get("LLM_MODEL", "mlx-community/Qwen2.5-7B-Instruct-4bit")
        self.timeout = float(os.environ.get("LLM_TIMEOUT_S", "180"))
        self._c = httpx.Client(timeout=self.timeout)

    def available(self) -> bool:
        try:
            return self._c.get(f"{self.base_url}/models", timeout=5).status_code == 200
        except httpx.HTTPError:
            return False

    def complete_json(self, system: str, user: str) -> dict:
        body = {"model": self.model, "temperature": 0, "seed": 7, "max_tokens": 400,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        last = ""
        for attempt in range(6):
            t0 = time.perf_counter()
            try:
                r = self._c.post(f"{self.base_url}/chat/completions", json=body)
            except httpx.HTTPError as e:
                last = repr(e)
                time.sleep(2 * (attempt + 1))
                continue
            ms = int((time.perf_counter() - t0) * 1000)
            if r.status_code == 429 or r.status_code >= 500:
                last = f"http {r.status_code}"
                time.sleep(3 * (attempt + 1))
                continue
            if r.status_code != 200:
                raise LLMError(f"http {r.status_code}: {r.text[:200]}")
            payload = r.json()
            content = payload["choices"][0]["message"]["content"] or ""
            usage = payload.get("usage") or {}
            try:
                data = parse_json_object(content)
            except json.JSONDecodeError:
                last = f"bad json {content[:120]!r}"
                body = {**body, "temperature": 0.3, "seed": 8 + attempt,
                        "messages": body["messages"] + [{"role": "assistant", "content": content},
                                                        {"role": "user", "content": "Reply again with only the JSON object."}]}
                continue
            return {"data": data, "ms": ms, "prompt_tokens": usage.get("prompt_tokens", 0),
                    "completion_tokens": usage.get("completion_tokens", 0)}
        raise LLMError(f"gave up: {last}")
