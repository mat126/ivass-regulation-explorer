import io
import urllib.error

import pytest

from ivass_reg.fetch import Fetcher, SourceRefused


class _Resp(io.BytesIO):
    def __init__(self, body):
        super().__init__(body)
        self.headers = type("H", (), {"get_content_charset": lambda self: "utf-8"})()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _opener(codes):
    calls = []

    def op(req, timeout=None):
        calls.append(req.full_url)
        code = codes[min(len(calls) - 1, len(codes) - 1)]
        if code != 200:
            raise urllib.error.HTTPError(req.full_url, code, "x", {"Retry-After": "0"}, None)
        assert req.headers["User-agent"].startswith("ivass-regulation-explorer")
        return _Resp(b"<html>ok</html>")
    return op, calls


def test_delay_retry_and_cache(tmp_path):
    waits = []
    op, calls = _opener([429, 200])
    f = Fetcher("https://www.ivass.it", "ivass-regulation-explorer (test)", delay=5, cache_dir=tmp_path,
                sleep=waits.append, opener=op)
    assert f.get("/a.html") == "<html>ok</html>"
    assert waits == [0.0, ] or waits[0] == 0.0           # Retry-After: 0 honoured
    assert f.get("/a.html") == "<html>ok</html>" and len(calls) == 2   # second read from the cache


def test_refused(tmp_path):
    op, _ = _opener([429])
    f = Fetcher("https://www.ivass.it", "ivass-regulation-explorer (test)", delay=0, sleep=lambda s: None, opener=op)
    with pytest.raises(SourceRefused):
        f.get("/a.html")
    op, _ = _opener([403])
    with pytest.raises(SourceRefused):
        Fetcher("https://www.ivass.it", "ivass-regulation-explorer (test)", delay=0, sleep=lambda s: None, opener=op).get("/b")
