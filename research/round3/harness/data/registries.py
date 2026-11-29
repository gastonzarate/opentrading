"""Historial de versiones de paquetes: npm, PyPI y crates.io (APIs públicas, sin key).

Cada función devuelve un DataFrame [version, published_at (UTC)] ordenado por fecha; `published_at` es el instante en que
la versión es pública (available_at). `major_bumps()` selecciona la PRIMERA versión estable de cada major (X.0.0 sin
prerelease) posterior a la primera versión estable observada.
"""
from __future__ import annotations

import re

import pandas as pd

from ..cache import cached_frame
from ..http import get_json

SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def npm(pkg: str) -> pd.DataFrame:
    def fetch():
        j = get_json(f"https://registry.npmjs.org/{pkg.replace('/', '%2F')}")
        t = j.get("time", {})
        return pd.DataFrame([{"version": v, "published_at": pd.Timestamp(ts).tz_convert("UTC")} for v, ts in t.items() if v not in ("created", "modified")])

    return _fin(cached_frame("registries", f"npm/{pkg.replace('/', '__')}", fetch, ttl=24 * 3600.0, meta={"url": f"https://registry.npmjs.org/{pkg}"}))


def pypi(pkg: str) -> pd.DataFrame:
    def fetch():
        j = get_json(f"https://pypi.org/pypi/{pkg}/json")
        rows = []
        for v, files in j["releases"].items():
            ts = [pd.Timestamp(f["upload_time_iso_8601"]) for f in files if f.get("upload_time_iso_8601")]
            if ts:
                rows.append({"version": v, "published_at": min(ts).tz_convert("UTC")})
        return pd.DataFrame(rows)

    return _fin(cached_frame("registries", f"pypi/{pkg}", fetch, ttl=24 * 3600.0, meta={"url": f"https://pypi.org/pypi/{pkg}/json"}))


def crates(pkg: str) -> pd.DataFrame:
    def fetch():
        j = get_json(f"https://crates.io/api/v1/crates/{pkg}")
        return pd.DataFrame([{"version": v["num"], "published_at": pd.Timestamp(v["created_at"]).tz_convert("UTC")} for v in j["versions"]])

    return _fin(cached_frame("registries", f"crates/{pkg}", fetch, ttl=24 * 3600.0, meta={"url": f"https://crates.io/api/v1/crates/{pkg}"}))


def _fin(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["published_at"] = pd.to_datetime(df["published_at"], utc=True).dt.as_unit("ns")
    return df.sort_values("published_at").reset_index(drop=True)


def stable(df: pd.DataFrame) -> pd.DataFrame:
    m = df["version"].str.extract(SEMVER)
    ok = m.notna().all(axis=1)
    out = df[ok].copy()
    out[["major", "minor", "patch"]] = m[ok].astype(int)
    return out


def major_bumps(df: pd.DataFrame) -> pd.DataFrame:
    s = stable(df)
    if s.empty:
        return s
    first = s.groupby("major")["published_at"].min()
    bumps = []
    seen = s["major"].iloc[0]
    for maj, ts in first.sort_values().items():
        if maj > seen and (s[(s["major"] == maj)].sort_values("published_at").iloc[0][["minor", "patch"]] == 0).all():
            bumps.append((maj, ts))
        seen = max(seen, maj)
    return pd.DataFrame(bumps, columns=["major", "published_at"])


def minor_bumps(df: pd.DataFrame) -> pd.DataFrame:
    s = stable(df)
    if s.empty:
        return s
    first = s.groupby(["major", "minor"])["published_at"].min().reset_index().sort_values("published_at")
    return first.iloc[1:][["major", "minor", "published_at"]].reset_index(drop=True)
