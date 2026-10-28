"""K2-20 — Bump de versión MAYOR de un SDK oficial (npm / PyPI / crates.io) como señal pre-catalizador.

Diseño fijado ANTES de mirar resultados:
- Mapa paquete -> token (manual, oficial/primario del ecosistema; solo tokens con par spot USDT en Binance y ≥1 año de historial
  antes de cada evento). Evento = PRIMERA versión estable X.0.0 de cada major posterior al primer major observado (sin
  prerelease). available_at = timestamp de publicación del registry; entrada en el primer cierre diario >= ese instante.
- Retorno RELATIVO: token/BTC (controla el mercado). CAR a 14 días (30D de la ficha como variante). expected_sign=+1.
- Placebo: entradas aleatorias del mismo token (mismo régimen BTC 200dMA, ventana sin eventos), 5000 réplicas.
- Variantes: (1) major bump 14D [primaria]; (2) major bump 30D; (3) bumps MENORES (x.y.0) 14D como control de especificidad
  (si el efecto fuera 'cualquier release', aparecería también ahí).
- N moderado: se reporta potencia (n eventos y n activos). No-solapado: eventos del mismo token a <14d no se solapan en placebo.
"""
import _t3 as t
import numpy as np
import pandas as pd
from harness.data import binance, registries as reg

SUPPORT = "T3 (apoyo a T5)"
ID, TITLE = "K2-20", "NPM/PyPI Dependency-Release Pre-Catalyst (major bumps de SDK)"
PKGS = [  # (registro, paquete, ticker Binance)
    ("npm", "ethers", "ETH"), ("pypi", "web3", "ETH"), ("npm", "@solana/web3.js", "SOL"), ("pypi", "solana", "SOL"),
    ("crates", "solana-sdk", "SOL"), ("npm", "@chainlink/contracts", "LINK"), ("npm", "@cosmjs/stargate", "ATOM"),
    ("npm", "near-api-js", "NEAR"), ("npm", "@polkadot/api", "DOT"), ("npm", "@avalabs/avalanchejs", "AVAX"),
    ("npm", "xrpl", "XRP"), ("pypi", "xrpl-py", "XRP"), ("npm", "tronweb", "TRX"), ("npm", "algosdk", "ALGO"), ("pypi", "py-algorand-sdk", "ALGO"),
    ("npm", "@stellar/stellar-sdk", "XLM"), ("npm", "@hashgraph/sdk", "HBAR"), ("npm", "@onflow/fcl", "FLOW"),
    ("npm", "@aptos-labs/ts-sdk", "APT"), ("npm", "@mysten/sui", "SUI"), ("npm", "@arbitrum/sdk", "ARB"),
    ("npm", "@eth-optimism/sdk", "OP"), ("npm", "@injectivelabs/sdk-ts", "INJ"), ("npm", "@uniswap/sdk-core", "UNI"),
    ("npm", "@aave/contract-helpers", "AAVE"), ("npm", "@ton/ton", "TON"), ("npm", "@dfinity/agent", "ICP"),
    ("npm", "@multiversx/sdk-core", "EGLD"), ("crates", "near-sdk", "NEAR"), ("pypi", "cosmpy", "ATOM"),
]
bench = t.btc("1d")
fr = t.funding()
px, majors, minors, failed = {}, [], [], []
for registry, pkg, tick in PKGS:
    try:
        df = getattr(reg, registry)(pkg)
        mb, mi = reg.major_bumps(df), reg.minor_bumps(df)
    except Exception as e:  # noqa: BLE001
        failed.append((registry, pkg, str(e)[:60])); continue
    if tick not in px:
        try:
            px[tick] = binance.klines(f"{tick}USDT", "1d", "spot")["close"]
        except Exception as e:  # noqa: BLE001
            failed.append((tick, "klines", str(e)[:60])); continue
    majors += [{"key": tick, "avail": a, "pkg": f"{registry}:{pkg}"} for a in mb["published_at"]]
    minors += [{"key": tick, "avail": a, "pkg": f"{registry}:{pkg}"} for a in mi["published_at"]]
majors, minors = pd.DataFrame(majors), pd.DataFrame(minors)
# no solapar: un evento por token por ventana de 14d (el primero)
def thin(ev, gap="14D"):
    out = []
    for k, g in ev.groupby("key"):
        last = None
        for _, r in g.sort_values("avail").iterrows():
            if last is None or r["avail"] - last >= pd.Timedelta(gap):
                out.append(r); last = r["avail"]
    return pd.DataFrame(out)


majors, minors = thin(majors), thin(minors)
variants = [
    {"name": "major_14d", "primary": True, "description": "token/BTC [0,+14d] tras major bump del SDK", "result": t.pooled_event(majors, px, bench, 14, 1, seed=1)},
    {"name": "major_30d", "description": "idem 30d", "result": t.pooled_event(majors, px, bench, 30, 1, seed=2)},
    {"name": "minor_14d", "description": "control: bumps menores x.y.0 14d", "result": t.pooled_event(minors, px, bench, 14, 1, seed=3)},
]
npk = len(PKGS) - len([f for f in failed if f[1] != "klines"])
t.finalize(ID, TITLE, variants, [
    {"name": "npm registry (campo time)", "url": "https://registry.npmjs.org/", "range": "2016..2026"},
    {"name": "PyPI JSON API", "url": "https://pypi.org/pypi/web3/json", "range": "2016..2026"},
    {"name": "crates.io API", "url": "https://crates.io/api/v1/crates/solana-sdk", "range": "2016..2026"},
    t.src(t.SRC_BINANCE, bench)],
    notes=("Sesgo de supervivencia: tokens elegidos con información de hoy (existen y cotizan en Binance); universo point-in-time no armado (barato solo con listados históricos de Binance). Costo: 2 patas (0.16 % RT). "
           f"{len(majors)} major bumps en {majors['key'].nunique()} tokens ({npk} paquetes con datos); {len(minors)} minor bumps como control. "
           f"Fallos de descarga: {failed}. P&L aproximado par token/BTC. Mapa paquete↔token manual (sesgo de selección posible: se eligieron SDKs primarios sin mirar retornos)."),
    tester=SUPPORT)
