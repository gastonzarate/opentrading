"""Propuestas de gobernanza de Snapshot (hub.snapshot.org/graphql, público, sin key).

`proposals(space)` -> DataFrame [id, space, created, start, end, votes, scores_total, state, title] (UTC). `votes` es el número
final de votantes: se conoce al cierre (`end`); durante la votación crece (available_at = end para el valor final).
"""
from __future__ import annotations

import pandas as pd
import requests

from ..cache import cached_frame

URL = "https://hub.snapshot.org/graphql"
Q = ('query($space:String!,$skip:Int!){ proposals(first:1000, skip:$skip, where:{space:$space}, orderBy:"created", orderDirection:asc)'
     '{ id title created start end votes scores_total state } }')


def proposals(space: str) -> pd.DataFrame:
    def fetch():
        rows, skip = [], 0
        while True:
            r = requests.post(URL, json={"query": Q, "variables": {"space": space, "skip": skip}}, timeout=60)
            r.raise_for_status()
            page = r.json()["data"]["proposals"]
            rows += page
            if len(page) < 1000:
                break
            skip += 1000
        df = pd.DataFrame(rows)
        if df.empty:
            return pd.DataFrame(columns=["id", "space", "created", "start", "end", "votes", "scores_total", "state", "title"])
        df["space"] = space
        for c in ("created", "start", "end"):
            df[c] = pd.to_datetime(df[c], unit="s", utc=True).dt.as_unit("ns")
        return df

    return cached_frame("snapshot_org", f"proposals/{space}", fetch, ttl=24 * 3600.0, meta={"url": URL, "space": space})
