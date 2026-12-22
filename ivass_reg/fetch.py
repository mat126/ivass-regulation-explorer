"""Polite HTTP client for ivass.it.

- An honest user agent (robots.txt blocks generic ones such as wget, libwww and Java).
- A pause between requests (robots.txt asks for 5 seconds).
- Retries after the wait the server asks for on 429/503 (Retry-After), then gives up.
- Optional page cache (data/cache/), to repeat a run without downloading again.
"""
from __future__ import annotations

import hashlib
import time
import urllib.error
import urllib.parse
import urllib.request
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from pathlib import Path

RETRY_STATUS = (429, 503)


class SourceRefused(Exception):
    """The site keeps refusing the requests (429/503 after the retries, or 403)."""


class Fetcher:
    def __init__(self, base_url: str, user_agent: str, delay: float = 5.0, timeout: float = 60,
                 cache_dir=None, attempts: int = 3, max_wait: float = 120, sleep=time.sleep, opener=None):
        self.base_url = base_url.rstrip("/")
        self.user_agent = user_agent
        self.delay = delay
        self.timeout = timeout
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.attempts = attempts
        self.max_wait = max_wait
        self.sleep = sleep
        self.opener = opener or urllib.request.urlopen
        self._last = None
        self.requests = 0

    def url(self, path_or_url: str) -> str:
        return urllib.parse.urljoin(self.base_url + "/", path_or_url)

    def _cache_path(self, url: str, suffix: str = ".html") -> Path | None:
        if not self.cache_dir:
            return None
        return self.cache_dir / (hashlib.sha256(url.encode()).hexdigest()[:20] + suffix)

    def get(self, path_or_url: str, use_cache: bool = True) -> str:
        url = self.url(path_or_url)
        cp = self._cache_path(url)
        if use_cache and cp and cp.exists():
            return cp.read_text(encoding="utf-8")
        raw, charset = self._download(url)
        text = raw.decode(charset or "utf-8", errors="replace")
        if cp:
            cp.parent.mkdir(parents=True, exist_ok=True)
            cp.write_text(text, encoding="utf-8")
        return text

    def get_bytes(self, path_or_url: str, use_cache: bool = True, cache_only: bool = False) -> bytes:
        """A document (PDF). cache_only=True: never download (FileNotFoundError if not cached)."""
        url = self.url(path_or_url)
        cp = self._cache_path(url, ".bin")
        if use_cache and cp and cp.exists():
            return cp.read_bytes()
        if cache_only:
            raise FileNotFoundError(url)
        raw, _ = self._download(url)
        if cp:
            cp.parent.mkdir(parents=True, exist_ok=True)
            cp.write_bytes(raw)
        return raw

    def _wait_turn(self):
        if self._last is not None:
            left = self.delay - (time.monotonic() - self._last)
            if left > 0:
                self.sleep(left)

    def _download(self, url: str) -> tuple[bytes, str | None]:
        req = urllib.request.Request(url, headers={"User-Agent": self.user_agent})
        for attempt in range(1, self.attempts + 1):
            self._wait_turn()
            try:
                self.requests += 1
                with self.opener(req, timeout=self.timeout) as resp:
                    raw = resp.read()
                    charset = resp.headers.get_content_charset()
                self._last = time.monotonic()
                return raw, charset
            except urllib.error.HTTPError as exc:
                self._last = time.monotonic()
                if exc.code == 403:
                    raise SourceRefused(f"HTTP 403 from {url}") from exc
                if exc.code not in RETRY_STATUS:
                    raise
                if attempt == self.attempts:
                    raise SourceRefused(f"HTTP {exc.code} from {url} after {self.attempts} attempts") from exc
                self.sleep(_wait_seconds(exc.headers.get("Retry-After"), attempt, self.max_wait))
        raise AssertionError("unreachable")


def _wait_seconds(retry_after, attempt: int, cap: float) -> float:
    if retry_after:
        try:
            return min(float(retry_after), cap)
        except ValueError:
            try:
                delta = (parsedate_to_datetime(retry_after) - datetime.now(timezone.utc)).total_seconds()
                return min(max(delta, 0), cap)
            except (TypeError, ValueError):
                pass
    return min(30.0 * attempt, cap)
