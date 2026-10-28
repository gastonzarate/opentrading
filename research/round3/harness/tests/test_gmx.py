"""El loader GMX no debe incluir el bucket horario en curso ni fechar un bucket antes de su cierre."""
import pandas as pd

from harness.data import gmx


def test_bucket_en_curso_no_entra_y_ts_es_cierre(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENTRADING_RESEARCH_CACHE", str(tmp_path))
    now = pd.Timestamp.now(tz="UTC")
    cur_start = int(now.floor("h").timestamp())
    prev_start = cur_start - 3600
    rows = [{"snapshotTimestamp": prev_start, "longOpenInterestUsd": str(2 * 10**30), "shortOpenInterestUsd": str(10**30)},
            {"snapshotTimestamp": cur_start, "longOpenInterestUsd": str(3 * 10**30), "shortOpenInterestUsd": str(10**30)}]
    monkeypatch.setattr(gmx, "_paged", lambda *a, **k: rows)
    monkeypatch.setattr(gmx, "cached_frame", lambda src, key, fetch, **kw: fetch())
    start = now.floor("h") - pd.Timedelta(hours=2)
    out = gmx.open_interest("0xTEST", start=start.tz_convert(None), end=now.tz_convert(None))
    assert len(out) == 1  # solo el bucket cerrado
    assert out.index[0] == pd.Timestamp(prev_start, unit="s", tz="UTC") + pd.Timedelta(hours=1)
    assert out.index[0] <= now
    assert abs(out["longOpenInterestUsd"].iloc[0] - 2.0) < 1e-9
