"""Certificate Transparency vía crt.sh (JSON público, sin key): primera aparición de cada subdominio.

`first_seen(domain)` -> DataFrame [name, first_seen (UTC)]: primer instante PÚBLICO de cada nombre (no wildcards) =
mínimo sobre sus certificados de max(not_before, entry_timestamp). Las CA antedatan `not_before` (Let's Encrypt 1 h; otras a la
medianoche o antes), por lo que el instante real en que el certificado se hace público es la entrada al log CT
(`entry_timestamp`). crt.sh es lento/intermitente: reintentos del cliente HTTP y caché de 3 días.
"""
from __future__ import annotations

import pandas as pd

from ..cache import cached_frame
from ..http import get_json


ANTEDATE_LAG = pd.Timedelta("2D")  # cota de antedatado de not_before (CA/B Forum Baseline Requirements permiten hasta 48 h) cuando crt.sh no trae entry_timestamp


def public_rows(j: list, domain: str) -> pd.DataFrame:
    """Filas (name, public_at). public_at = max(not_before, entry_timestamp) si el JSON trae entry_timestamp; si no
    (crt.sh actual no lo devuelve en la consulta masiva), not_before + 2 días: los Baseline Requirements del CA/B Forum
    permiten antedatar notBefore hasta 48 h (Let's Encrypt 1 h), así que +2 días es una cota segura del primer instante público."""
    rows = []
    for c in j:
        nb = pd.Timestamp(c["not_before"]).tz_localize("UTC")
        et = c.get("entry_timestamp")
        ts = max(nb, pd.Timestamp(et).tz_localize("UTC")) if et else nb + ANTEDATE_LAG
        for n in str(c["name_value"]).split("\n"):
            n = n.strip().lower()
            if n and "*" not in n and n.endswith(domain):
                rows.append((n, ts))
    return pd.DataFrame(rows, columns=["name", "ts"])


def first_seen(domain: str) -> pd.DataFrame:
    def fetch():
        j = get_json("https://crt.sh/", {"q": f"%.{domain}", "output": "json"})
        df = public_rows(j, domain)
        g = df.groupby("name")["ts"].min().reset_index().rename(columns={"ts": "first_seen"})
        g["first_seen"] = pd.to_datetime(g["first_seen"], utc=True).dt.as_unit("ns")
        return g

    try:
        return cached_frame("crtsh", f"first_seen_v2/{domain}", fetch, ttl=3 * 86400.0, meta={"url": f"https://crt.sh/?q=%25.{domain}&output=json", "lag": "entry_timestamp o not_before+1d"})
    except Exception:  # crt.sh intermitente (502/404): reutiliza la caché v1 (mínimo de not_before) y suma la cota de antedatado
        def never():
            raise RuntimeError("sin caché v1")

        g = cached_frame("crtsh", f"first_seen/{domain}", never, ttl=None, meta={})
        g = g.copy()
        g["first_seen"] = g["first_seen"] + ANTEDATE_LAG
        return g
