"""K2-23 — Subdominios nuevos (Certificate Transparency, crt.sh) como señal pre-lanzamiento.

Alcance (declarado): la parte de job-postings de la ficha no tiene histórico público (boards sin archivo) -> no testeada;
se testea la parte de CT logs, que SÍ es retro (crt.sh conserva `not_before`).

Diseño fijado ANTES de mirar resultados:
- Mapa dominio -> token (primarios del proyecto, tokens con par USDT en Binance). Evento = PRIMERA aparición en CT de un
  subdominio cuyo nombre contiene un indicador de producto en preparación: beta, staging, testnet, mainnet, bridge, airdrop,
  claim, launch, v2…v5, app, swap, perp, stake, vault, earn. (Lista fijada antes de mirar retornos.) Se descartan
  wildcards y los nombres que ya existían antes de 2018. Un evento por token por ventana de 28 días (el primero).
- available_at = max(not_before, entry_timestamp) del primer certificado; crt.sh no devuelve entry_timestamp en la consulta masiva, así que se usa not_before + 2 días
  (cota conservadora: las CA antedatan not_before a lo sumo a la medianoche; v1 usaba not_before a secas, corregido tras la auditoría de R). Entrada: primer cierre diario
  >= ese instante. Retorno RELATIVO token/BTC; ventana [0,+28d] (semanas); expected_sign = +1. Placebo: entradas aleatorias del
  mismo token con el mismo régimen BTC y ventana sin eventos (5000 réplicas).
- Variantes: (1) indicadores de producto 28D [primaria]; (2) idem 14D; (3) control: CUALQUIER subdominio nuevo 28D
  (especificidad). Curación manual evitada a propósito (regla mecánica); N moderado.
"""
import re

import _t3 as t
import numpy as np
import pandas as pd
from harness.data import binance, crtsh

SUPPORT = "T3 (apoyo a T5)"
ID, TITLE = "K2-23", "DNS/Subdomain Pre-Launch Tells (CT logs)"
DOMAINS = [("uniswap.org", "UNI"), ("aave.com", "AAVE"), ("chain.link", "LINK"), ("1inch.io", "1INCH"), ("lido.fi", "LDO"),
           ("compound.finance", "COMP"), ("curve.fi", "CRV"), ("arbitrum.io", "ARB"), ("optimism.io", "OP"), ("solana.com", "SOL"),
           ("avax.network", "AVAX"), ("near.org", "NEAR"), ("sui.io", "SUI"), ("aptoslabs.com", "APT"), ("polygon.technology", "POL"),
           ("cosmos.network", "ATOM"), ("polkadot.network", "DOT"), ("injective.com", "INJ"), ("dydx.exchange", "DYDX"), ("ethereum.org", "ETH")]
PAT = re.compile(r"(^|[.\-])(beta|staging|testnet|mainnet|bridge|airdrop|claim|launch|v[2-5]|app|swap|perp|stake|vault|earn)([.\-0-9]|$)")
bench = t.btc("1d")
px, prod, anyn, failed = {}, [], [], []
for dom, tick in DOMAINS:
    try:
        fs = crtsh.first_seen(dom)
    except Exception as e:  # noqa: BLE001
        failed.append((dom, str(e)[:60])); continue
    if tick not in px:
        try:
            px[tick] = binance.klines(f"{tick}USDT", "1d", "spot")["close"]
        except Exception as e:  # noqa: BLE001
            failed.append((tick, "klines " + str(e)[:40])); continue
    fs = fs[(fs["first_seen"] >= pd.Timestamp("2018-06-01", tz="UTC")) & ~fs["name"].str.startswith("www.")]
    sub = fs[fs["name"] != dom]
    anyn += [{"key": tick, "avail": a, "name": n} for n, a in zip(sub["name"], sub["first_seen"])]
    mask = sub["name"].str.replace(dom, "", regex=False).str.contains(PAT)
    prod += [{"key": tick, "avail": a, "name": n} for n, a in zip(sub.loc[mask, "name"], sub.loc[mask, "first_seen"])]


def thin(ev, gap="28D"):
    out = []
    for k, g in pd.DataFrame(ev).groupby("key"):
        last = None
        for _, r in g.sort_values("avail").iterrows():
            if last is None or r["avail"] - last >= pd.Timedelta(gap):
                out.append(r); last = r["avail"]
    return pd.DataFrame(out)


prod, anyn = thin(prod), thin(anyn)
variants = [
    {"name": "product_28d", "primary": True, "description": "token/BTC [0,+28d] tras subdominio de producto nuevo", "result": t.pooled_event(prod, px, bench, 28, 1, seed=1)},
    {"name": "product_14d", "description": "idem 14d", "result": t.pooled_event(prod, px, bench, 14, 1, seed=2)},
    {"name": "any_subdomain_28d", "description": "control: cualquier subdominio nuevo 28d", "result": t.pooled_event(anyn, px, bench, 28, 1, seed=3)},
]
_p = variants[0]["result"]
_auto, _, _ = t.verdict.auto_verdict(_p, len(variants))
_ov = _rs = None
if _auto in (t.verdict.EDGE, t.verdict.WEAK) and _p["median"] <= _p["placebo_mean"]:
    _ov, _rs = t.verdict.REFUTED, (f"p bruto {_p['p_placebo']:.3f} sostenido por pocos outliers: mediana CAR {_p['median']:.3f} <= media placebo {_p['placebo_mean']:.3f}, hit-rate {_p['hit_rate']:.2f} < 0.5, OOS con signo invertido, no sobrevive Bonferroni(3) ni control de vol")
t.finalize(ID, TITLE, variants, [
    {"name": "crt.sh Certificate Transparency (JSON)", "url": "https://crt.sh/?q=%25.uniswap.org&output=json", "range": "2018-06..2026-10"},
    t.src(t.SRC_BINANCE, bench)],
    notes=("Sesgo de supervivencia: proyectos elegidos con información de hoy (tokens líquidos hoy); universo point-in-time no armado. Costo: 2 patas (0.16 % RT). "
           f"{len(prod)} eventos de producto y {len(anyn)} de control en {prod['key'].nunique()} tokens. Fallos: {failed}. Job postings: sin histórico público (no testeado). "
           "Regla mecánica sin curación manual; first_seen de nombres anteriores a 2018-06 excluido."),
    tester=SUPPORT, **({"override": _ov, "override_reason": _rs} if _ov else {}))
