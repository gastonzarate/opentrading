"""Familia Investigación #20 · G1 fees de gas por cadena (DefiLlama summary/fees). Reglas: PREREG_INV20_chainfees.md (fb53f10).
Reutiliza el runner de Inv #18 (run_inv18_stbl.py) cambiando datos, universo, señal y N; agrega la correlación de rangos con S1.
Uso: ~/.cache/opentrading_round4/venv/bin/python research/inv20_chainfees/run_inv20_chainfees.py → out/results.json y DONE."""
import datetime as dt, json, os, pathlib, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "inv18_stbl"))
import run_inv18_stbl as K  # noqa: E402
C18 = pathlib.Path.home() / ".cache/opentrading_inv18"
CH = {"ethereum": "ETH", "solana": "SOL", "bsc": "BNB", "tron": "TRX", "avalanche": "AVAX", "arbitrum": "ARB", "polygon": ["MATIC", "POL"],
      "optimism": "OP", "aptos": "APT", "sui": "SUI", "ton": "TON", "near": "NEAR", "sei": "SEI", "fantom": "FTM", "cardano": "ADA",
      "algorand": "ALGO", "stellar": "XLM", "xrpl": "XRP", "celo": "CELO", "mantle": "MNT", "hedera": "HBAR", "injective": "INJ",
      "starknet": "STRK", "zksync-era": "ZK", "litecoin": "LTC", "bitcoin-cash": "BCH", "dogecoin": "DOGE", "filecoin": "FIL",
      "cosmos-hub": "ATOM", "polkadot": "DOT", "hyperliquid-l1": "HYPE", "sonic": "S", "berachain": "BERA", "kaia": "KAIA"}


def to_series():
    out = C18 / "data/fees"; out.mkdir(parents=True, exist_ok=True); syms = []
    for slug, t in CH.items():
        f = C18 / "chainfees" / f"{slug}.json"
        try: tdc = json.loads(f.read_text()).get("totalDataChart") or []
        except Exception: tdc = []
        s = {dt.datetime.utcfromtimestamp(int(a)).date().isoformat(): v for a, v in tdc if v and v > 0}
        if len(s) < K.MIN_DAYS: continue
        for x in (t if isinstance(t, list) else [t]):
            (out / f"{x}USDT.json").write_text(json.dumps(s)); syms.append(f"{x}USDT")
    return syms


def sig_fees(kind, X, P, Qv, L, _orig=K.signal):
    if kind != "fees":
        return _orig(kind, X, P, Qv, L)
    a = X.rolling(L, min_periods=L).sum(); q = Qv.rolling(L, min_periods=L).sum()
    return np.log(a / a.shift(L)) - np.log(q / q.shift(L))


if __name__ == "__main__":
    syms = to_series()
    K.UNIV = syms; K.signal = sig_fees; K.HYP = {"G1": "fees"}; K.N_VIGENTE = 905
    K.OUT = os.path.join(HERE, "out"); K.rng = np.random.default_rng(20)
    K.main()
    res = json.load(open(os.path.join(K.OUT, "results.json")))
    D, C, Q = K.load_market()
    for L, q in K.VARIANTS:
        S = K.build("fees", syms, D, C, Q, L)[2]
        res["variants"][f"G1_L{L}_q{round(q, 2)}"]["rankcorr_S1"] = K.rankcorr(S, K.build("stbl", syms, D, C, Q, L)[2])
    res["universe"] = syms
    json.dump(res, open(os.path.join(K.OUT, "results.json"), "w"), indent=1)
