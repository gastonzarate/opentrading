import pytest

from harness.data import binance_cms as b


class _R:
    def __init__(self, code, body=None):
        self.status_code, self._b = code, body

    def json(self):
        return self._b


class _S:
    def __init__(self, seq):
        self.seq, self.n = seq, 0

    def get(self, url, params=None, timeout=None):
        r = self.seq[min(self.n, len(self.seq) - 1)]
        self.n += 1
        return r


OK = _R(200, {"data": {"catalogs": [{"articles": [], "total": 0}]}})


def test_retries_429_then_succeeds():
    s = _S([_R(429), _R(429), OK])
    sleeps = []
    j = b._page({"catalogId": 48}, sleep=sleeps.append, session=s)
    assert j["data"]["catalogs"] and s.n == 3 and sleeps == [2.0, 4.0]


def test_fails_loudly_after_max_retries():
    s = _S([_R(429)])
    with pytest.raises(b.CmsError):
        b._page({"catalogId": 48}, sleep=lambda x: None, session=s)
    assert s.n == b.MAX_TRIES
