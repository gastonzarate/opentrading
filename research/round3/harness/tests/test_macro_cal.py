import pandas as pd

from harness.data.macro_cal import dedupe_month


def test_cpi_keeps_last_date_per_month():
    d = pd.Series(pd.to_datetime(["2026-08-12", "2026-09-01", "2026-09-11", "2026-10-14"]))
    out = dedupe_month(d, "cpi")
    assert [x.strftime("%Y-%m-%d") for x in out] == ["2026-08-12", "2026-09-11", "2026-10-14"]


def test_nfp_prefers_friday_then_earliest():
    d = pd.Series(pd.to_datetime(["2024-02-02", "2024-02-09", "2024-03-06", "2024-03-08"]))
    out = dedupe_month(d, "nfp")
    assert [x.strftime("%Y-%m-%d") for x in out] == ["2024-02-02", "2024-03-08"]
