import pytest

from harness.data import edgar


def test_missing_env_fails_clearly(monkeypatch):
    monkeypatch.delenv("SEC_USER_AGENT", raising=False)
    with pytest.raises(RuntimeError, match="SEC_USER_AGENT"):
        edgar._get("https://data.sec.gov/submissions/CIK0000000001.json")


class _R:
    def __init__(self, code, body=None):
        self.status_code, self._b = code, body

    def json(self):
        return self._b


class _S:
    def __init__(self, seq):
        self.seq, self.n, self.headers_seen = seq, 0, []

    def get(self, url, headers=None, timeout=None):
        self.headers_seen.append(headers)
        r = self.seq[min(self.n, len(self.seq) - 1)]
        self.n += 1
        return r


def test_retries_and_sends_user_agent_from_env(monkeypatch):
    monkeypatch.setenv("SEC_USER_AGENT", "test-agent contact@example.invalid")
    s = _S([_R(429), _R(200, {"ok": 1})])
    out = edgar._get("https://data.sec.gov/x", sleep=lambda x: None, session=s)
    assert out == {"ok": 1} and s.n == 2 and s.headers_seen[0]["User-Agent"] == "test-agent contact@example.invalid"


def test_rate_limit_min_interval_is_at_most_5_per_second():
    assert edgar.MIN_INTERVAL >= 0.2
