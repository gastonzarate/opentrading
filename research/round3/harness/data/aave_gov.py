"""Gobernanza de Aave (v2 y v3) on-chain: propuestas ejecutadas con su título (IPFS).

- v2: Governance 0xEC56...252c (ProposalCreated/ProposalExecuted). La ejecución aplica el cambio (timelock ya cumplido).
- v3: Governance core 0x9AEE...2BC7 (ProposalCreated/ProposalExecuted en Ethereum); el payload se ejecuta en la cadena destino con un
  retraso de ~1 día: available_at del *evento de mercado* = ProposalExecuted en el core (conservador: antes del efecto real).
- Título: front-matter 'title:' del archivo IPFS (gateway ipfs.filebase.io; ipfs.io/dweb.link/w3s exigen service worker o dan 429/522).
"""
from __future__ import annotations

import re

import pandas as pd

from ..cache import cached_frame
from ..http import get
from . import chain

V2 = "0xEC568fffba86c094cf06b22134B23074DFE2252c"
V3 = "0x9AEE0B04504CeF83A65AC3f0e838D0593BCb2BC7"
GATEWAY = "https://ipfs.filebase.io/ipfs/"
_A = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def cid_v0(hex32: str) -> str:
    b = bytes.fromhex("1220" + hex32.removeprefix("0x"))
    n = int.from_bytes(b, "big")
    s = ""
    while n:
        n, r = divmod(n, 58)
        s = _A[r] + s
    return s


def _title(cid: str) -> str:
    try:
        txt = get(GATEWAY + cid, retries=3, timeout=40).text[:4000]
    except Exception as e:  # noqa: BLE001
        return f"(error {type(e).__name__})"
    m = re.search(r"^title:\s*[\"']?(.+?)[\"']?\s*$", txt, flags=re.M)
    return m.group(1).strip() if m else txt.strip().splitlines()[0][:200] if txt.strip() else ""


def proposals() -> pd.DataFrame:
    def fetch():
        rows = []
        # v2
        cr = chain.get_logs(V2, chain.topic("ProposalCreated(uint256,address,address,address[],uint256[],string[],bytes[],bool[],uint256,uint256,address,bytes32)"),
                            11_500_000, None, "aavegov_v2_created")
        ex = chain.get_logs(V2, chain.topic("ProposalExecuted(uint256,address)"), 11_500_000, None, "aavegov_v2_executed")
        exid = {chain.hex_words(d)[0]: b for d, b in zip(ex["data"], ex["block"])}
        for d, b in zip(cr["data"], cr["block"]):
            w = chain.hex_words(d)
            pid = w[0]
            rows.append(("v2", pid, int(b), exid.get(pid), cid_v0(hex(w[9])[2:].rjust(64, "0"))))
        # v3
        cr = chain.get_logs(V3, chain.topic("ProposalCreated(uint256,address,uint8,bytes32)"), 17_500_000, None, "aavegov_v3_created")
        ex = chain.get_logs(V3, chain.topic("ProposalExecuted(uint256)"), 17_500_000, None, "aavegov_v3_executed")
        exid = {int(t, 16): b for t, b in zip(ex["t1"], ex["block"])}
        for t, d, b in zip(cr["t1"], cr["data"], cr["block"]):
            pid = int(t, 16)
            rows.append(("v3", pid, int(b), exid.get(pid), cid_v0(d[2:66])))
        df = pd.DataFrame(rows, columns=["ver", "id", "created_block", "executed_block", "cid"])
        df["title"] = [_title(c) for c in df["cid"]]
        df["executed_block"] = df["executed_block"].astype("float64")
        return df
    df = cached_frame("aave_gov", "proposals_v2_v3", fetch, ttl=86400 * 365,
                      meta={"url": "https://ipfs.filebase.io/ipfs/ + eth_getLogs Aave Governance v2/v3"})
    df["created_ts"] = chain.block_ts(df["created_block"]).array
    ts_map = chain.block_ts(df["executed_block"].dropna().astype("int64").drop_duplicates())
    lut = dict(zip(df["executed_block"].dropna().astype("int64").drop_duplicates(), ts_map.array))
    df["executed_ts"] = pd.to_datetime(df["executed_block"].map(lambda b: lut.get(int(b)) if pd.notna(b) else pd.NaT), utc=True)
    return df
