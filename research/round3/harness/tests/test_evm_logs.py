import pandas as pd

from harness.data import evm_logs


def test_block_times_interpolates_in_nanoseconds(monkeypatch):
    anchors = pd.DataFrame({"block": [1000, 2000], "ts": pd.to_datetime(["2024-01-01 00:00:00", "2024-01-01 03:20:00"], utc=True)})
    monkeypatch.setattr(evm_logs, "_anchors", lambda lo, hi, every=50_000: anchors)
    out = evm_logs.block_times(pd.Series([1000, 1500, 2000]), 1000, 2000)
    assert out[0] == pd.Timestamp("2024-01-01 00:00:00", tz="UTC")
    assert out[1] == pd.Timestamp("2024-01-01 01:40:00", tz="UTC")
    assert out[2].year == 2024
