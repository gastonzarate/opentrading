"""Snapshot del leaderboard de Hyperliquid con fecha explícita (sin red) y data_end por defecto en el veredicto."""
import numpy as np
import pandas as pd
import pytest

from harness import battery, cache, verdict
from harness.data import hl_wallets as hw


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("OT_RESEARCH_CACHE", str(tmp_path))
    monkeypatch.delenv("OT_DATA_END", raising=False)

    def no_net(*a, **k):
        raise AssertionError("no debe ir a la red")

    monkeypatch.setattr(hw, "session", no_net)
    df = pd.DataFrame({"account_value": [1.0, 2.0]}, index=pd.Index(["0xa", "0xb"], name="address"))
    cache.cached_frame("hl_wallets", "leaderboard/2026-10-28", lambda: df, meta={"url": hw.LEADERBOARD})
    return tmp_path


def test_snapshot_date_from_data_end_reads_cache(env, monkeypatch):
    monkeypatch.setenv("OT_DATA_END", "2026-10-28T00:00Z")
    lb = hw.leaderboard()
    assert lb.attrs["snapshot_date"] == "2026-10-28" and len(lb) == 2
    src = hw.snapshot_source()
    assert src["snapshot_date"] == "2026-10-28" and src["url"] == hw.LEADERBOARD
    assert "snapshot 2026-10-28 (descargado" in src["range"] and "supervivencia" in src["notes"]


def test_snapshot_date_param_and_missing_past_snapshot(env, monkeypatch):
    assert hw.leaderboard("2026-10-28").attrs["snapshot_date"] == "2026-10-28"
    monkeypatch.setenv("OT_DATA_END", "2026-10-28T00:00Z")
    assert hw.resolve_snapshot_date("2026-09-01") == "2026-09-01"  # el parámetro manda sobre OT_DATA_END
    with pytest.raises(RuntimeError, match="no hay snapshot del leaderboard del 2026-09-01"):
        hw.leaderboard("2026-09-01")  # pasado y no cacheado: no se baja el de hoy con otra fecha
    assert "no está en caché" in hw.snapshot_source("2026-09-01")["range"]
    monkeypatch.delenv("OT_DATA_END")
    assert hw.resolve_snapshot_date() == pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d")


def test_verdict_data_end_fallback(tmp_path, monkeypatch):
    monkeypatch.setenv("OT_RESULTS_DIR", str(tmp_path))
    monkeypatch.delenv("OT_DATA_END", raising=False)
    rng = np.random.default_rng(0)
    idx = pd.date_range("2020-01-01", periods=300, freq="1D", tz="UTC")
    res = battery.continuous(pd.Series(rng.standard_normal(300), index=idx),
                             pd.Series(100 * np.exp(np.cumsum(0.02 * rng.standard_normal(300))), index=idx),
                             ["1D"], expected_sign=1, n_perm=50)
    src = [{"name": "s", "url": "file://x", "range": ""}]
    assert res["data_end"] is None
    assert verdict.write_result("K1-91", "a", variants=[{"name": "a", "result": res, "primary": True}],
                                data_sources=src)["data_end"] is None
    monkeypatch.setenv("OT_DATA_END", "2026-10-28T00:00Z")  # p. ej. panel propio que no pasó por battery
    doc = verdict.write_result("K1-92", "b", variants=[{"name": "a", "result": res, "primary": True}], data_sources=src)
    assert doc["data_end"] == str(pd.Timestamp("2026-10-28", tz="UTC"))
    res2 = dict(res, data_end="2026-01-01 00:00:00+00:00")  # si el resultado trae data_end, se respeta
    assert verdict.write_result("K1-90", "c", variants=[{"name": "a", "result": res2, "primary": True}],
                                data_sources=src)["data_end"] == "2026-01-01 00:00:00+00:00"
