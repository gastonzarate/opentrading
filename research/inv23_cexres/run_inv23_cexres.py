"""Familia Investigación #23 (T-69) · CX1 flujo neto a wallets de exchanges por token (DefiLlama CEX). Reglas: PREREG_INV23_cexres.md.
Reutiliza el runner de Inv #18 (run_inv18_stbl.py) cambiando datos, universo, señal y N; agrega la correlación de rangos con LS1.
Uso: uv run --with pandas --with numpy python research/inv23_cexres/run_inv23_cexres.py → out/results.json y out/DONE_CX1."""
import json, os, pathlib, sys, collections
import numpy as np
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "inv18_stbl"))
sys.path.insert(0, HERE)
import run_inv18_stbl as K  # noqa: E402
import count_cexres as CC  # noqa: E402
CXD = pathlib.Path.home() / ".cache/opentrading_inv18/data/cexres"
STABLE = {"USDT", "USDC", "FDUSD", "BUSD", "DAI", "TUSD", "USDE", "USD1", "PYUSD", "USDD"}


def dump():
    """Saldos en unidades sumados en 9 exchanges; los saltos de 1 día > 40 % (alta/baja de direcciones) se anulan."""
    CXD.mkdir(parents=True, exist_ok=True)
    units = collections.defaultdict(lambda: collections.defaultdict(float))
    for c in CC.CEX:
        p = os.path.join(CC.D, f"p_{c}.json")
        if not os.path.exists(p):
            continue
        for r in json.load(open(p)).get("tokens") or []:
            d = pd.Timestamp(r["date"], unit="s").normalize()
            for s, v in r["tokens"].items():
                units[CC.ALIAS.get(s.upper(), s.upper())][d] += float(v or 0)
    first = set(pd.read_pickle(K.ALL)["close"].columns)
    for t, s in units.items():
        if t in STABLE:
            continue
        syms = [x for x in (t + "USDT", "1000" + t + "USDT") if x in first]
        if t == "MATIC":
            syms = [x for x in ("MATICUSDT", "POLUSDT") if x in first]
        if not syms:
            continue
        s = pd.Series(s).sort_index().asfreq("D").ffill()
        s = s[s > 0]
        if len(s) < 200:
            continue
        dl = np.log(s).diff().fillna(0.0)
        dl[dl.abs() > np.log(1 + CC.JUMP)] = 0.0
        adj = np.exp(dl.cumsum())
        for x in syms[:1] if t != "MATIC" else syms:
            json.dump({d.date().isoformat(): float(v) for d, v in adj.items()}, open(CXD / f"{x}.json", "w"))


def sig(kind, X, P, Qv, L, _orig=K.signal):
    if kind == "lst":  # LS1 de Inv #22b, solo para la correlación de rangos
        return np.log(X / X.shift(L)) - np.log(P / P.shift(L))
    if kind != "cexres":
        return _orig(kind, X, P, Qv, L)
    return -np.log(X / X.shift(L))  # entradas netas a exchanges → corto; salidas → largo


if __name__ == "__main__":
    if not any(CXD.glob("*.json")):
        dump()
    syms = sorted(p.stem for p in CXD.glob("*.json"))
    K.DATA = str(CXD.parent)
    K.UNIV = syms; K.signal = sig; K.HYP = {"CX1": "cexres"}; K.N_VIGENTE = int(os.environ.get("N_VIGENTE", "917"))
    K.OUT = os.path.join(HERE, "out"); K.rng = np.random.default_rng(23)
    K.main()
    res = json.load(open(os.path.join(K.OUT, "results.json")))
    D, C, Q = K.load_market()
    for L, q in K.VARIANTS:
        S = K.build("cexres", syms, D, C, Q, L)[2]
        res["variants"][f"CX1_L{L}_q{round(q, 2)}"]["rankcorr_LS1"] = K.rankcorr(S, K.build("lst", syms, D, C, Q, L)[2])
    res["universe"] = syms
    json.dump(res, open(os.path.join(K.OUT, "results.json"), "w"), indent=1)
    open(os.path.join(K.OUT, "DONE_CX1"), "w").write("ok\n")
