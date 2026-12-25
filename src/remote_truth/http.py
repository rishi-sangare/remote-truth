"""Polite HTTP client: a clear User-Agent, at most one request per second per host, retries on
429/5xx with backoff, and an on-disk cache of raw responses so a crawl can be replayed offline."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

USER_AGENT = "remote-truth/0.1 (job-posting eligibility research crawler; 1 req/s per host)"


class PoliteClient:
    def __init__(self, cache_dir: Path | None = None, min_interval_s: float = 1.0,
                 timeout_s: float = 30.0, offline: bool = False):
        self.cache_dir = cache_dir
        self.min_interval_s = min_interval_s
        self.offline = offline
        self._last: dict[str, float] = {}
        self._client = httpx.Client(timeout=timeout_s, follow_redirects=True,
                                    headers={"User-Agent": USER_AGENT,
                                             "Accept": "application/json, text/html;q=0.9"})
        self.requests_made = 0
        self.cache_hits = 0
        self.fetch_times: list[str] = []  # when each response used was fetched (cache or live)

    def _cache_path(self, url: str) -> Path | None:
        if not self.cache_dir:
            return None
        h = hashlib.sha1(url.encode()).hexdigest()[:16]
        return self.cache_dir / urlparse(url).netloc / f"{h}.json"

    def _wait(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            gap = time.monotonic() - last
            if gap < self.min_interval_s:
                time.sleep(self.min_interval_s - gap)
        self._last[host] = time.monotonic()

    def get(self, url: str, use_cache: bool = True) -> tuple[int, str]:
        """Return (status, body). Status 0 means the request failed after retries."""
        cp = self._cache_path(url)
        if use_cache and cp and cp.exists():
            self.cache_hits += 1
            d = json.loads(cp.read_text())
            self.fetch_times.append(d.get("fetched_at", ""))
            return d["status"], d["body"]
        if self.offline:
            return 0, ""
        host = urlparse(url).netloc
        status, body = 0, ""
        for attempt in range(4):
            self._wait(host)
            try:
                r = self._client.get(url)
            except httpx.HTTPError:
                time.sleep(2 * (attempt + 1))
                continue
            self.requests_made += 1
            status, body = r.status_code, r.text
            if status == 429 or status >= 500:
                wait = float(r.headers.get("retry-after") or 0) or 3.0 * (attempt + 1)
                time.sleep(min(wait, 30))
                continue
            break
        self.fetch_times.append(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        if cp and status in (200, 404):
            cp.parent.mkdir(parents=True, exist_ok=True)
            cp.write_text(json.dumps({"url": url, "status": status, "body": body,
                                      "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}))
        return status, body

    def head_status(self, url: str) -> tuple[int, str]:
        """(status, redirect location) without following redirects. Used to confirm a job is closed."""
        host = urlparse(url).netloc
        for attempt in range(3):
            self._wait(host)
            try:
                r = self._client.get(url, follow_redirects=False)
            except httpx.HTTPError:
                time.sleep(2 * (attempt + 1))
                continue
            self.requests_made += 1
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(3 * (attempt + 1))
                continue
            return r.status_code, r.headers.get("location", "")
        return 0, ""

    def get_json(self, url: str, use_cache: bool = True):
        status, body = self.get(url, use_cache)
        if status != 200:
            return status, None
        try:
            return status, json.loads(body)
        except json.JSONDecodeError:
            return status, None
