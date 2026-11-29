import pandas as pd

from harness.data import altvenues


def test_close_indexed_at_candle_end(monkeypatch):
    t0 = int(pd.Timestamp("2024-01-01 00:00", tz="UTC").timestamp() * 1000)
    monkeypatch.setitem(altvenues.VENUES, "fake", lambda tk, a, b: [(t0, 1.0), (t0 + 3_600_000, 2.0), (t0, 1.0)])
    monkeypatch.setattr(altvenues, "cached_frame", lambda src, key, fetch, **kw: fetch())
    s = altvenues.hourly("fake", "X", pd.Timestamp("2024-01-01", tz="UTC"), pd.Timestamp("2024-01-02", tz="UTC"))
    assert list(s.index) == [pd.Timestamp("2024-01-01 01:00", tz="UTC"), pd.Timestamp("2024-01-01 02:00", tz="UTC")]
    assert list(s.values) == [1.0, 2.0]
