"""BigQuery con las reglas del protocolo aplicadas dentro de la función.

Credenciales: solo por la variable de entorno GOOGLE_APPLICATION_CREDENTIALS (ruta a la
service account de solo lectura). Este módulo nunca abre, lee ni imprime ese archivo;
lo usa la librería de Google.

    export GOOGLE_APPLICATION_CREDENTIALS=/ruta/a/la/service-account.json
    from harness.data import bigquery
    df = bigquery.query(sql, tester="T4", hid="K4-03", max_gb=20)

Cada llamada:
1. dry-run (gratis) para estimar bytes;
2. rechaza si la estimación supera `max_gb` o el cupo restante del tester o el total (1 TB);
3. ejecuta con `maximum_bytes_billed` = max_gb (BigQuery corta la consulta si se pasa);
4. registra en ~/.cache/opentrading-research/bq-ledger.csv (con lock):
   date,tester,id,gb,dry_run_gb,cache_hit,job_id,note  (gb = bytes facturados);
5. cachea el resultado en parquet por hash del SQL (repetir no consulta otra vez).
"""
from __future__ import annotations

import csv
import hashlib
import os
from pathlib import Path

import pandas as pd
from filelock import FileLock

from ..cache import cached_frame
from ..paths import data_dir

GB = 1024 ** 3
QUOTAS_GB = {"T4": 400.0, "T5": 400.0, "T2-for-T5": 250.0}  # T2-for-T5: 250 GB cedidos por el TL del cupo de T5 (K2-09)
DEFAULT_QUOTA_GB = 50.0
TOTAL_CAP_GB = 1000.0
LEDGER_COLS = ["date", "tester", "id", "gb", "dry_run_gb", "cache_hit", "job_id", "note"]


class QuotaError(RuntimeError):
    pass


def ledger_path() -> Path:
    return Path(os.environ.get("OT_BQ_LEDGER", data_dir().parent / "bq-ledger.csv"))


def ledger() -> pd.DataFrame:
    p = ledger_path()
    if not p.exists():
        return pd.DataFrame(columns=LEDGER_COLS)
    df = pd.read_csv(p)
    df["gb"] = pd.to_numeric(df["gb"], errors="coerce").fillna(0.0)
    return df


def used_gb(tester: str | None = None) -> float:
    df = ledger()
    if tester is not None:
        df = df[df["tester"] == tester]
    return float(df["gb"].sum())


def quota_gb(tester: str) -> float:
    return QUOTAS_GB.get(tester, DEFAULT_QUOTA_GB)


def _append(row: dict) -> None:
    p = ledger_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(p) + ".lock", timeout=60):
        new = not p.exists()
        with p.open("a", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=LEDGER_COLS)
            if new:
                w.writeheader()
            w.writerow({k: row.get(k, "") for k in LEDGER_COLS})


def _client():
    if not os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
        raise RuntimeError("GOOGLE_APPLICATION_CREDENTIALS no está definida: exportar la RUTA de la service "
                           "account de solo lectura (no copiar su contenido)")
    from google.cloud import bigquery as bq

    return bq.Client()


def dry_run_gb(sql: str, client=None) -> float:
    from google.cloud import bigquery as bq

    client = client or _client()
    job = client.query(sql, job_config=bq.QueryJobConfig(dry_run=True, use_query_cache=False))
    return job.total_bytes_processed / GB


def query(sql: str, *, tester: str, hid: str, max_gb: float, note: str = "", client=None,
          use_cache: bool = True) -> pd.DataFrame:
    """Ejecuta `sql` con dry-run previo, tope de facturación y registro en el ledger."""
    if max_gb <= 0:
        raise ValueError("max_gb debe ser > 0")
    key = hashlib.sha256(sql.encode()).hexdigest()[:24]

    def fetch():
        from google.cloud import bigquery as bq

        cl = client or _client()
        est = dry_run_gb(sql, cl)
        rem_t = quota_gb(tester) - used_gb(tester)
        rem_all = TOTAL_CAP_GB - used_gb()
        if est > max_gb:
            raise QuotaError(f"dry-run estima {est:.2f} GB > max_gb={max_gb}")
        if est > rem_t:
            raise QuotaError(f"dry-run estima {est:.2f} GB > cupo restante de {tester} ({rem_t:.2f} GB)")
        if est > rem_all:
            raise QuotaError(f"dry-run estima {est:.2f} GB > cupo total restante ({rem_all:.2f} GB)")
        cfg = bq.QueryJobConfig(maximum_bytes_billed=int(max_gb * GB), use_query_cache=True)
        job = cl.query(sql, job_config=cfg)
        df = job.result().to_dataframe()
        _append({"date": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"), "tester": tester, "id": hid,
                 "gb": round((job.total_bytes_billed or 0) / GB, 4), "dry_run_gb": round(est, 4),
                 "cache_hit": bool(job.cache_hit), "job_id": job.job_id, "note": note})
        return df

    if not use_cache:
        return fetch()
    return cached_frame("bigquery", f"{hid}/{key}", fetch, meta={"url": "bigquery", "sql_sha256": key, "tester": tester})
