"""Certificate Transparency vía crt.sh (JSON público, sin key): primera aparición de cada subdominio.

`first_seen(domain)` -> DataFrame [name, first_seen (UTC)]: mínimo `not_before` de los certificados que cubren `name`
(no wildcards). `not_before` es la emisión del certificado, que entra a los logs CT en ese momento (público desde entonces).
crt.sh es lento/intermitente: reintentos del cliente HTTP y caché de 3 días.
"""
from __future__ import annotations

import pandas as pd

from ..cache import cached_frame
from ..http import get_json


def first_seen(domain: str) -> pd.DataFrame:
    def fetch():
        j = get_json("https://crt.sh/", {"q": f"%.{domain}", "output": "json"})
        rows = []
        for c in j:
            ts = pd.Timestamp(c["not_before"]).tz_localize("UTC")
            for n in str(c["name_value"]).split("\n"):
                n = n.strip().lower()
                if n and "*" not in n and n.endswith(domain):
                    rows.append((n, ts))
        df = pd.DataFrame(rows, columns=["name", "ts"])
        g = df.groupby("name")["ts"].min().reset_index().rename(columns={"ts": "first_seen"})
        g["first_seen"] = pd.to_datetime(g["first_seen"], utc=True).dt.as_unit("ns")
        return g

    return cached_frame("crtsh", f"first_seen/{domain}", fetch, ttl=3 * 86400.0, meta={"url": f"https://crt.sh/?q=%25.{domain}&output=json"})
