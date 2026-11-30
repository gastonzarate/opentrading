"""Familia Investigación #22 (reemplazo) · LS1 flujo neto a liquid staking por token (DefiLlama). Reglas: PREREG_INV22_lst.md.
Reutiliza el runner de Inv #18 (run_inv18_stbl.py) cambiando datos, universo, señal y N; agrega la correlación de rangos con S1.
Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv22_lst/run_inv22_lst.py → out/results.json y DONE."""
import json, os, pathlib, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "inv18_stbl"))
import run_inv18_stbl as K  # noqa: E402
LST = pathlib.Path.home() / ".cache/opentrading_inv18/data/lst"


def sig_lst(kind, X, P, Qv, L, _orig=K.signal):
    if kind != "lst":
        return _orig(kind, X, P, Qv, L)
    return np.log(X / X.shift(L)) - np.log(P / P.shift(L))


if __name__ == "__main__":
    syms = sorted(p.stem for p in LST.glob("*.json"))
    K.UNIV = syms; K.signal = sig_lst; K.HYP = {"LS1": "lst"}; K.N_VIGENTE = 913
    K.OUT = os.path.join(HERE, "out"); K.rng = np.random.default_rng(22)
    K.main()
    res = json.load(open(os.path.join(K.OUT, "results.json")))
    D, C, Q = K.load_market()
    for L, q in K.VARIANTS:
        S = K.build("lst", syms, D, C, Q, L)[2]
        res["variants"][f"LS1_L{L}_q{round(q, 2)}"]["rankcorr_S1"] = K.rankcorr(S, K.build("stbl", syms, D, C, Q, L)[2])
    res["universe"] = syms
    json.dump(res, open(os.path.join(K.OUT, "results.json"), "w"), indent=1)
