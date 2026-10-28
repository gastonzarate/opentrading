"""Clasifica propuestas de gobernanza de Aave (títulos) en eventos (ts, símbolo Binance). Reglas fijadas antes de mirar retornos."""
from __future__ import annotations

import json
import re

import pandas as pd

from . import aave_gov

ALIAS = {"ETH": "ETHUSDT", "WETH": "ETHUSDT", "STETH": "ETHUSDT", "WSTETH": "ETHUSDT", "RETH": "ETHUSDT", "CBETH": "ETHUSDT",
         "LINK": "LINKUSDT", "UNI": "UNIUSDT", "MKR": "MKRUSDT", "SNX": "SNXUSDT", "CRV": "CRVUSDT", "BAL": "BALUSDT",
         "YFI": "YFIUSDT", "ENS": "ENSUSDT", "1INCH": "1INCHUSDT", "SUSHI": "SUSHIUSDT", "XSUSHI": "SUSHIUSDT", "MATIC": "MATICUSDT",
         "WMATIC": "MATICUSDT", "MANA": "MANAUSDT", "ENJ": "ENJUSDT", "BAT": "BATUSDT", "ZRX": "ZRXUSDT", "KNC": "KNCUSDT", "LRC": "LRCUSDT",
         "GRT": "GRTUSDT", "COMP": "COMPUSDT", "LDO": "LDOUSDT", "ARB": "ARBUSDT", "OP": "OPUSDT", "AVAX": "AVAXUSDT", "WAVAX": "AVAXUSDT",
         "SOL": "SOLUSDT", "BNB": "BNBUSDT", "S": "SUSDT", "ETHX": "ETHUSDT", "WEETH": "ETHUSDT", "EZETH": "ETHUSDT", "RSETH": "ETHUSDT",
         "TBTC": None, "WBTC": None, "CBBTC": None, "LBTC": None, "BTC": None}
TIGHT = re.compile(r"\b(freez\w*|deprecat\w*|offboard\w*|off-board\w*|sunset\w*|phase[- ]?out|pause[d]?\s+\w+\s+borrow\w*|disable\s+(?:borrow\w*|collateral)|"
                   r"remove\s+\w+\s+as\s+collateral|reduc\w*\s+(?:ltv|liquidation threshold|supply cap|borrow cap)|lower\w*\s+(?:ltv|liquidation threshold)|wind[- ]?down)\b", re.I)
ONBOARD = re.compile(r"\b(onboard\w*|asset listing|list(?:ing)?\b|add(?:ing)?\s+\w+\s+(?:as|to)|enable\s+\w+\s+as\s+collateral|new\s+asset)\b", re.I)
STABLE = re.compile(r"\b(usdc|usdt|dai|usde|susde|gho|frax|lusd|usdp|tusd|eurs|ageur|pt-|susd|crvusd|rlusd|pyusd|usdg|usds|ausd|usd0)\b", re.I)


def clean_title(t: str) -> str:
    if t.startswith("{"):
        m = re.search(r'"title"\s*:\s*"(.*?)"', t)
        if m:
            return m.group(1)
    return t


def classified() -> pd.DataFrame:
    d = aave_gov.proposals()
    d = d[d["executed_ts"].notna()].copy()
    d["title"] = d["title"].map(clean_title)
    d = d.sort_values("executed_ts")

    def asset(t):
        toks = {x.upper() for x in re.findall(r"[A-Za-z0-9]+", t)}
        hits = {ALIAS[x] for x in toks if x in ALIAS}
        syms = {h for h in hits if h}
        return (syms.pop() if len(syms) == 1 else None) if hits - {None} else None
    d["sym"] = d["title"].map(asset)
    d["tight"] = d["title"].str.contains(TIGHT.pattern, flags=re.I, regex=True)
    d["onboard"] = d["title"].str.contains(ONBOARD.pattern, flags=re.I, regex=True) & ~d["title"].str.contains(STABLE.pattern, flags=re.I, regex=True)
    d["risk_mixed"] = d["title"].str.contains(r"risk param|ltv|liquidation (?:threshold|bonus)|collateral efficiency", case=False, regex=True)
    return d
