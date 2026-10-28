"""BigQuery sin red: cliente falso que verifica dry-run, tope, cupo y ledger."""
import pandas as pd
import pytest

from harness.data import bigquery

GB = bigquery.GB


class _Job:
    def __init__(self, cfg, processed):
        self.cfg, self.total_bytes_processed = cfg, processed
        self.total_bytes_billed, self.cache_hit, self.job_id = processed, False, "job-1"

    def result(self):
        return self

    def to_dataframe(self):
        return pd.DataFrame({"x": [1, 2]})


class _Client:
    def __init__(self, gb):
        self.gb, self.calls = gb, []

    def query(self, sql, job_config):
        self.calls.append(job_config)
        return _Job(job_config, int(self.gb * GB))


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("OT_RESEARCH_CACHE", str(tmp_path))
    monkeypatch.setenv("OT_BQ_LEDGER", str(tmp_path / "bq-ledger.csv"))
    return tmp_path


def test_query_dry_run_cap_ledger_and_cache(env):
    cl = _Client(2.0)
    df = bigquery.query("select 1", tester="T4", hid="K4-01", max_gb=5, client=cl)
    assert len(df) == 2
    assert cl.calls[0].dry_run and not cl.calls[1].dry_run
    assert cl.calls[1].maximum_bytes_billed == 5 * GB
    led = bigquery.ledger()
    assert led[["tester", "id"]].values.tolist() == [["T4", "K4-01"]] and led["gb"].iloc[0] == pytest.approx(2.0)
    bigquery.query("select 1", tester="T4", hid="K4-01", max_gb=5, client=cl)  # sale de caché local
    assert len(cl.calls) == 2 and len(bigquery.ledger()) == 1


def test_query_rejected_over_max_and_quota(env):
    with pytest.raises(bigquery.QuotaError, match="max_gb"):
        bigquery.query("select 2", tester="T1", hid="K1-01", max_gb=1, client=_Client(3.0))
    bigquery._append({"date": "x", "tester": "T1", "id": "K1-01", "gb": 49.5})
    with pytest.raises(bigquery.QuotaError, match="cupo restante de T1"):
        bigquery.query("select 3", tester="T1", hid="K1-01", max_gb=10, client=_Client(1.0))
    assert bigquery.used_gb("T1") == pytest.approx(49.5)


def test_requires_env_var(env, monkeypatch):
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    with pytest.raises(RuntimeError, match="GOOGLE_APPLICATION_CREDENTIALS"):
        bigquery.query("select 4", tester="T5", hid="K2-01", max_gb=1)
