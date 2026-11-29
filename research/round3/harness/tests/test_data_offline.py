import datetime as dt
import json
import threading
import time

import numpy as np
import pandas as pd
import pytest

from harness import battery, cache, verdict
from harness.data import calendars, cftc
from harness.http import NotFound

# Calendario oficial 2026 (https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm)
OFFICIAL_2026 = {1: [5, 9, 16, 23, 30], 2: [6, 13, 20, 27], 3: [6, 13, 20, 27], 4: [3, 10, 17, 24],
                 5: [1, 8, 15, 22, 29], 6: [5, 12, 22, 26], 7: [6, 10, 17, 24, 31], 8: [7, 14, 21, 28],
                 9: [4, 11, 18, 25], 10: [2, 9, 16, 23, 30], 11: [6, 16, 20, 30], 12: [4, 11, 18, 28]}


def test_cot_release_rule_matches_official_2026():
    tuesdays = pd.date_range("2025-12-30", "2026-12-22", freq="W-TUE")
    got = sorted(cftc.release_date(t.date()) for t in tuesdays)
    want = sorted(dt.date(2026, m, d) for m, ds in OFFICIAL_2026.items() for d in ds)
    assert got == want


def test_cot_release_overrides_and_time():
    assert cftc.release_date(dt.date(2025, 10, 21)) == dt.date(2025, 12, 2)
    assert cftc.release_date(dt.date(2019, 1, 15)) == dt.date(2019, 2, 13)  # anunciado 12-feb + 1 día de margen
    t = cftc.release_time("2024-03-05")  # viernes 8-mar-2024 15:30 ET (EST) = 20:30 UTC
    assert t == pd.Timestamp("2024-03-08 20:30", tz="UTC")
    t = cftc.release_time("2024-07-09")  # EDT -> 19:30 UTC
    assert t == pd.Timestamp("2024-07-12 19:30", tz="UTC")


CURRENT_HTML = """
<div class="panel-heading"><h4><a id="1">2024 FOMC Meetings</a></h4></div>
<div class="fomc-meeting__month col"><strong>January</strong></div><div class="fomc-meeting__date col">30-31</div>
<div class="fomc-meeting__month col"><strong>Apr/May</strong></div><div class="fomc-meeting__date col">30-1</div>
<div class="fomc-meeting__month col"><strong>June</strong></div><div class="fomc-meeting__date col">11-12*</div>
<div class="panel-heading"><h4><a id="2">2025 FOMC Meetings</a></h4></div>
<div class="fomc-meeting__month col"><strong>August</strong></div><div class="fomc-meeting__date col">22 (notation vote)</div>
"""
HIST_HTML = """<h5 class="x">March 2 (unscheduled) Meeting - 2020</h5><h5>March 17-18 (cancelled) Meeting - 2020</h5>
<h5>Jul/Aug 31-1 Meeting - 2018</h5><h5 class="x">October 4 (unscheduled) - 2019</h5>"""


def test_fomc_parsers():
    cur = calendars.parse_current_page(CURRENT_HTML)
    assert [(e["end"], e["kind"], e["sep"]) for e in cur] == [
        (dt.date(2024, 1, 31), "scheduled", False), (dt.date(2024, 5, 1), "scheduled", False),
        (dt.date(2024, 6, 12), "scheduled", True), (dt.date(2025, 8, 22), "notation_vote", False)]
    hist = calendars.parse_historical_page(HIST_HTML, 2020)
    assert [(e["end"], e["kind"]) for e in hist] == [
        (dt.date(2020, 3, 2), "unscheduled"), (dt.date(2020, 3, 18), "cancelled"),
        (dt.date(2018, 8, 1), "scheduled"), (dt.date(2019, 10, 4), "unscheduled")]
    t = calendars._announce_time({"end": dt.date(2024, 5, 1), "kind": "scheduled"})
    assert t == pd.Timestamp("2024-05-01 18:00", tz="UTC")  # 14:00 EDT
    assert calendars._announce_time({"end": dt.date(2020, 3, 2), "kind": "unscheduled"}) == \
        pd.Timestamp("2020-03-03 15:00", tz="UTC")


def test_cache_lock_idempotent(tmp_path, monkeypatch):
    monkeypatch.setenv("OT_RESEARCH_CACHE", str(tmp_path))
    calls = []

    def fetch():
        calls.append(1)
        time.sleep(0.3)
        return pd.DataFrame({"x": [1, 2, 3]})

    out = []
    ths = [threading.Thread(target=lambda: out.append(cache.cached_frame("t", "a/b", fetch))) for _ in range(4)]
    [t.start() for t in ths]
    [t.join() for t in ths]
    assert len(calls) == 1 and all(len(o) == 3 for o in out)
    cache.cached_frame("t", "a/b", fetch)
    assert len(calls) == 1
    assert (tmp_path / "data" / "t" / "a" / "b.parquet.meta.json").exists()


def test_cache_ttl_and_negative(tmp_path, monkeypatch):
    monkeypatch.setenv("OT_RESEARCH_CACHE", str(tmp_path))
    n = []

    def fetch():
        n.append(1)
        return pd.DataFrame({"x": [len(n)]})

    cache.cached_frame("t", "ttl", fetch, ttl=0.0)
    cache.cached_frame("t", "ttl", fetch, ttl=0.0)
    assert len(n) == 2  # TTL vencido -> se vuelve a bajar
    miss = []

    def gone():
        miss.append(1)
        raise NotFound("x")

    for _ in range(2):
        with pytest.raises(NotFound):
            cache.cached_frame("t", "missing", gone)
    assert len(miss) == 1  # el segundo 404 sale del cache negativo


def _toy_result():
    rng = np.random.default_rng(0)
    idx = pd.date_range("2020-01-01", periods=800, freq="1D", tz="UTC")
    z = pd.Series(rng.standard_normal(800), index=idx)
    close = pd.Series(100 * np.exp(np.cumsum(0.02 * rng.standard_normal(800))), index=idx)
    return battery.continuous(z, close, ["1D"], expected_sign=1, n_perm=200, rule=np.sign)


def test_verdict_write_schema_and_md(tmp_path, monkeypatch):
    monkeypatch.setenv("OT_RESULTS_DIR", str(tmp_path))
    res = _toy_result()
    doc = verdict.write_result(
        "K1-99", "Toy", variants=[{"name": "base", "result": res, "primary": True},
                                                        {"name": "alt", "result": res}],
        data_sources=[{"name": "synthetic", "url": "file://none", "range": "2020-2022"}], notes="test")
    j = json.loads((tmp_path / "K1-99.json").read_text())
    for k in verdict.REQUIRED:
        assert k in j
    assert j["n_variants"] == 2 and j["verdict"] in verdict.VERDICTS and doc["block"] == "K1"
    md = (tmp_path / "K1.md").read_text()
    assert "| [K1-99](K1-99.json) | Toy |" in md
    verdict.rebuild()
    assert (tmp_path / "K1.md").read_text() == md
    with pytest.raises(ValueError):
        verdict.write_result("K1-98", "x", variants=[{"name": "a", "result": res}],
                             data_sources=[{"name": "s", "url": "u", "range": ""}])  # sin primaria
    with pytest.raises(ValueError):
        verdict.write_data_gated("K1-97", "x", attempts=[{"source": "Coinglass", "url": "https://x"}])  # sin result
    g = verdict.write_data_gated("K1-96", "x", attempts=[{"source": "Coinglass", "url": "https://coinglass.com",
                                                          "result": "403", "price": "US$29/mes"}])
    assert g["verdict"] == verdict.GATED
