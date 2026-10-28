"""Loaders de fuentes públicas de T5. Cada serie se indexa por available_at (UTC)."""
from __future__ import annotations

import time

import pandas as pd

from harness.cache import cached_frame
from harness.http import get_json


def btc_difficulty() -> pd.DataFrame:
    """Ajustes de dificultad de BTC (mempool.space). Índice = timestamp del bloque del ajuste
    (instante en que el nuevo valor es público). Columnas: height, difficulty, change (fracción)."""
    url = "https://mempool.space/api/v1/mining/difficulty-adjustments"

    def fetch():
        rows = get_json(url)
        df = pd.DataFrame(rows, columns=["ts", "height", "difficulty", "change_pct"])
        df["available_at"] = pd.to_datetime(df["ts"], unit="s", utc=True)
        df["change"] = df["change_pct"] - 1.0  # el 4º campo es el cociente nuevo/anterior
        return df.set_index("available_at").sort_index()[["height", "difficulty", "change"]]

    return cached_frame("mempool", "difficulty_adjustments", fetch, ttl=6 * 3600, meta={"url": url})


def wikipedia_pageviews(article: str, start: str = "20150701", agent: str = "user") -> pd.Series:
    """Pageviews diarios (all-access, agent=user) de un artículo de en.wikipedia. Índice =
    día + 36 h (el día D, 00:00-24:00 UTC, se cierra a D+1 00:00; margen de 12 h para que la
    API lo publique), es decir available_at conservador."""
    import urllib.parse
    end = pd.Timestamp.now(tz="UTC").strftime("%Y%m%d")
    art = urllib.parse.quote(article, safe="")
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/"
           f"{agent}/{art}/daily/{start}/{end}")

    def fetch():
        items = get_json(url)["items"]
        df = pd.DataFrame(items)
        day = pd.to_datetime(df["timestamp"].str[:8], format="%Y%m%d", utc=True)
        return pd.DataFrame({"views": df["views"].astype(float).to_numpy()},
                            index=pd.DatetimeIndex(day + pd.Timedelta("36h"), name="available_at"))

    df = cached_frame("wikimedia", f"pv_{article}_{agent}", fetch, ttl=12 * 3600, meta={"url": url})
    return df["views"]


def binance_announcements(catalog_id: int) -> pd.DataFrame:
    """Todos los artículos de un catálogo de anuncios de Binance (CMS público). Índice =
    releaseDate (instante de publicación, UTC). Columnas: title, code, id."""
    url = "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"

    def fetch():
        rows, page = [], 1
        while True:
            d = get_json(url, params={"type": 1, "catalogId": catalog_id, "pageNo": page, "pageSize": 50})
            cat = d["data"]["catalogs"][0]
            arts = cat["articles"]
            rows += arts
            if not arts or len(rows) >= cat["total"]:
                break
            page += 1
        df = pd.DataFrame(rows)
        df["available_at"] = pd.to_datetime(df["releaseDate"], unit="ms", utc=True)
        return df.set_index("available_at").sort_index()[["title", "code", "id"]]

    return cached_frame("binance_cms", f"catalog_{catalog_id}", fetch, ttl=6 * 3600, meta={"url": url + f"?catalogId={catalog_id}"})


def binance_spot_delistings() -> pd.DataFrame:
    """Un renglón por (anuncio, token) de 'Binance Will Delist A, B and C on YYYY-MM-DD' (spot).
    t = releaseDate del anuncio (público); effective = fecha de baja anunciada."""
    import re
    ann = binance_announcements(161)
    rows = []
    for t, title in ann["title"].items():
        m = re.match(r"^Binance Will Delist (.+?)(?: and Cease Redemption.*)? on (\d{4}-\d{2}-\d{2})\s*$", title.strip())
        if not m:
            continue
        toks = [x for x in re.split(r",|\band\b|&", m.group(1)) for x in [x.strip()] if x]
        for tok in toks:
            if re.fullmatch(r"[A-Z0-9]{2,12}", tok):
                rows.append({"t": t, "token": tok, "effective": pd.Timestamp(m.group(2), tz="UTC"), "title": title})
    return pd.DataFrame(rows)


def _article_text(code: str) -> str:
    """Texto plano del cuerpo de un artículo del CMS de Binance (árbol JSON -> texto)."""
    d = get_json("https://www.binance.com/bapi/composite/v1/public/cms/article/detail/query", params={"articleCode": code})
    body = d["data"]["body"]
    import json

    def walk(n):
        if isinstance(n, dict):
            if n.get("node") == "text":
                return n.get("text", "")
            return "".join(walk(c) for c in n.get("child", []))
        return ""

    return walk(json.loads(body)) if body else ""


def binance_spot_listings() -> pd.DataFrame:
    """Anuncios 'Binance Will List X (SYM) ...' con la hora de apertura de trading publicada en el
    cuerpo. t = releaseDate (publicación); open_at = primera fecha-hora UTC tras 'open trading'."""
    import re
    ann = binance_announcements(48)
    ann = ann[ann["title"].str.match(r"^Binance Will List ")]

    def fetch():
        rows = []
        for t, r in ann.iterrows():
            m = re.search(r"\(([A-Z0-9]{2,12})\)", r["title"])
            sym = m.group(1) if m else None
            txt = ""
            for attempt in range(4):
                try:
                    time.sleep(1.5)
                    txt = _article_text(r["code"])
                    break
                except Exception:
                    time.sleep(30 * (attempt + 1))
            mo = re.search(r"open trading[^.]{0,400}?(\d{4}-\d{2}-\d{2} \d{2}:\d{2})\s*\(UTC\)", txt, flags=re.S)
            if not mo:
                mo = re.search(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2})\s*\(UTC\)", txt)
            rows.append({"t": t, "symbol": sym, "title": r["title"], "code": r["code"],
                         "open_at": pd.Timestamp(mo.group(1), tz="UTC") if mo else pd.NaT})
        return pd.DataFrame(rows)

    return cached_frame("binance_cms", "spot_listings_v2", fetch, ttl=24 * 3600, meta={"url": "https://www.binance.com/en/support/announcement/list/48"})


def prefetch_klines(tasks, workers: int = 8):
    """tasks: iterable de (symbol, interval, market, start, end). Descarga en paralelo (la caché
    del harness ya serializa por clave) y devuelve {(symbol, market): Series de cierres}; los símbolos
    sin datos quedan en el segundo valor {(symbol, market): 'error'}."""
    from concurrent.futures import ThreadPoolExecutor

    from harness.data import binance

    out, err = {}, {}

    def one(t):
        sym, itv, mkt, st, en = t
        st = None if st is None else pd.Timestamp(st).tz_convert(None) if pd.Timestamp(st).tzinfo else pd.Timestamp(st)
        en = None if en is None else pd.Timestamp(en).tz_convert(None) if pd.Timestamp(en).tzinfo else pd.Timestamp(en)
        try:
            return (sym, mkt), binance.klines(sym, itv, mkt, start=st, end=en)["close"], None
        except Exception as exc:
            return (sym, mkt), None, f"{type(exc).__name__}: {str(exc)[:120]}"

    with ThreadPoolExecutor(workers) as ex:
        for k, v, e in ex.map(one, list(tasks)):
            if v is not None and len(v):
                out[k] = v
            else:
                err[k] = e or "vacío"
    return out, err


def binance_perp_debuts() -> pd.DataFrame:
    """Debuts de perps USDT-M anunciados en el CMS: token, t_ann (publicación) y t (primera vela 1h del
    perp en fapi = instante de debut, ya anunciado). Excluye tokens cuyo spot (1d) aparece < 14 días antes
    del perp (el evento es 'primera vez apalancable' de un token que ya tenía spot)."""
    import re

    from harness.data import binance

    ann = binance_announcements(48)
    ann = ann[ann["title"].str.contains(r"Futures Will Launch .*USD[^\s]*-M(?:argined)? ")]
    ann = ann[~ann["title"].str.contains("Coin-Margined|TradFi|Multiple")]
    rows = []
    for t, title in ann["title"].items():
        m = re.search(r"USD[^\s]*-M(?:argined)?\s+(.+?)\s+Perpetual Contracts?", title)
        if not m:
            continue
        for tok in re.split(r",|\band\b|&", m.group(1)):
            tok = tok.strip().replace("USDT", "")
            if re.fullmatch(r"[A-Z0-9]{2,15}", tok):
                rows.append({"t_ann": t, "token": tok, "title": title})
    df = pd.DataFrame(rows)

    def first(sym, mkt):
        try:
            return binance.first_kline_time(sym, mkt, "1h")
        except Exception:
            return pd.NaT

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(6) as ex:
        perp = list(ex.map(lambda x: first(x + "USDT", "um"), df["token"]))
        spot_sym = [x[4:] if x.startswith("1000") else x for x in df["token"]]
        spot = list(ex.map(lambda x: first(x + "USDT", "spot"), spot_sym))
    df["t"] = pd.to_datetime(perp, utc=True)
    df["spot_first"] = pd.to_datetime(spot, utc=True)
    df["spot_symbol"] = [x + "USDT" for x in spot_sym]
    return df


TENDERLY = "https://gateway.tenderly.co/public/mainnet"  # RPC público; acepta rangos largos y devuelve blockTimestamp
EVM_GOVERNORS = {  # token: [(address, nombre)]
    "COMP": [("0xc0dA01a04C3f3E0be433606045bB7017A7323E38", "GovernorAlpha"), ("0xc0Da02939E1441F497fd74F78cE7Decb17B66529", "GovernorBravo")],
    "UNI": [("0xC4e172459f1E7939D522503B81AFAaC1014CE6F6", "GovernorAlpha"), ("0x408ED6354d4973f66138C91495F2f2FCbd8724C3", "GovernorBravo")],
    "ENS": [("0x323A76393544d5ecca80cd6ef2A560C6a395b7E3", "Governor")],
    "GTC": [("0x9D4C63565D5618310271bF3F3c01b2954C1D1639", "GovernorBravo")],
}
TOPIC_QUEUED = "0x9a2e42fd6722813d69113e7d0079d3d940171428df7373df9c7f7617cfda2892"  # ProposalQueued(uint256,uint256)


def _eth_logs(address: str, topic: str, a: int, b: int) -> list:
    import requests
    for attempt in range(5):
        r = requests.post(TENDERLY, json={"jsonrpc": "2.0", "id": 1, "method": "eth_getLogs", "params": [
            {"address": address, "fromBlock": hex(a), "toBlock": hex(b), "topics": [topic]}]}, timeout=90)
        j = r.json()
        if "result" in j:
            return j["result"]
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"eth_getLogs falló {address}: {str(j)[:200]}")


def governance_queued() -> pd.DataFrame:
    """Propuestas puestas en cola en el Timelock (voto aprobado, delay de ejecución corriendo).
    t = blockTimestamp del evento ProposalQueued (instante público); eta = hora mínima de ejecución."""
    def fetch():
        rows = []
        for tok, lst in EVM_GOVERNORS.items():
            for addr, name in lst:
                for lg in _eth_logs(addr, TOPIC_QUEUED, 9_000_000, 99_000_000):
                    data = lg["data"][2:]
                    rows.append({"token": tok, "governor": name, "proposal_id": str(int(data[:64], 16)),
                                 "t": pd.Timestamp(int(lg["blockTimestamp"], 16), unit="s", tz="UTC"),
                                 "eta": pd.Timestamp(min(int(data[64:128], 16), 4_000_000_000), unit="s", tz="UTC"), "block": int(lg["blockNumber"], 16)})
        return pd.DataFrame(rows).sort_values("t").reset_index(drop=True)

    return cached_frame("evm_gov", "queued_v1", fetch, ttl=24 * 3600, meta={"url": TENDERLY})


GIT_REPOS = {  # token -> repo (release tags como señal de cadencia)
    "ETH": "ethereum/go-ethereum", "SOL": "anza-xyz/agave", "AVAX": "ava-labs/avalanchego", "ADA": "IntersectMBO/cardano-node",
    "NEAR": "near/nearcore", "ATOM": "cosmos/cosmos-sdk", "BNB": "bnb-chain/bsc", "MATIC": "0xPolygon/bor",
    "LINK": "smartcontractkit/chainlink", "ALGO": "algorand/go-algorand", "LTC": "litecoin-project/litecoin",
    "DOGE": "dogecoin/dogecoin", "XRP": "XRPLF/rippled", "FIL": "filecoin-project/lotus", "TRX": "tronprotocol/java-tron",
    "XLM": "stellar/stellar-core", "ETC": "etclabscore/core-geth", "ARB": "OffchainLabs/nitro",
}


def git_tag_dates(repo: str) -> pd.DataFrame:
    """Tags de un repo público de GitHub con su fecha (clon bare 'treeless', sin API ni token). Columna `tag`,
    índice = creatordate del tag (annotated: fecha del tagger; lightweight: fecha del commit)."""
    import subprocess

    from harness.paths import CACHE_ROOT

    def fetch():
        d = CACHE_ROOT / "git" / repo.replace("/", "__")
        if not (d / "HEAD").exists():
            d.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "clone", "--bare", "--filter=tree:0", "--quiet", f"https://github.com/{repo}.git", str(d)],
                           check=True, timeout=1800)
        else:
            subprocess.run(["git", "-C", str(d), "fetch", "--tags", "--quiet", "origin"], check=False, timeout=600)
        out = subprocess.run(["git", "-C", str(d), "for-each-ref", "--format=%(refname:short)|%(creatordate:iso-strict)", "refs/tags"],
                             check=True, capture_output=True, text=True).stdout
        rows = [l.split("|", 1) for l in out.splitlines() if "|" in l]
        df = pd.DataFrame(rows, columns=["tag", "ts"])
        df["available_at"] = pd.to_datetime(df["ts"], utc=True, errors="coerce")
        return df.dropna(subset=["available_at"]).set_index("available_at").sort_index()[["tag"]]

    return cached_frame("git_tags", repo.replace("/", "__"), fetch, ttl=7 * 24 * 3600, meta={"url": f"https://github.com/{repo}"})


NPM_PACKAGES = {  # token -> paquetes oficiales (SDK / librería cliente) del protocolo
    "SOL": ["@solana/web3.js", "@solana/spl-token"], "NEAR": ["near-api-js"], "LINK": ["@chainlink/contracts"],
    "UNI": ["@uniswap/sdk-core", "@uniswap/v3-sdk", "@uniswap/universal-router-sdk"], "AAVE": ["@aave/contract-helpers", "@aave/core-v3"],
    "DOT": ["@polkadot/api"], "AVAX": ["@avalabs/avalanchejs"], "XRP": ["xrpl"], "XLM": ["@stellar/stellar-sdk"],
    "ALGO": ["algosdk"], "ENS": ["@ensdomains/ensjs"], "ARB": ["@arbitrum/sdk"], "OP": ["@eth-optimism/sdk"],
    "MATIC": ["@maticnetwork/maticjs"], "INJ": ["@injectivelabs/sdk-ts"], "SUI": ["@mysten/sui"], "TON": ["@ton/ton"],
    "TRX": ["tronweb"], "APT": ["@aptos-labs/ts-sdk"], "ATOM": ["@cosmjs/stargate"], "COMP": ["@compound-finance/compound-js"],
    "SNX": ["@synthetixio/contracts"], "CRV": ["@curvefi/api"], "LDO": ["@lidofinance/lido-ethereum-sdk"], "GRT": ["@graphprotocol/graph-ts"],
    "ETH": ["ethers", "viem", "web3"], "FIL": ["@filecoin-shipyard/lotus-client-rpc"], "SEI": ["@sei-js/cosmjs"],
}


def npm_major_releases() -> pd.DataFrame:
    """Releases mayores estables (X.0.0, X>=1) de paquetes npm oficiales. t = time[version] del registro
    (instante de publicación en npm, público e inmutable)."""
    import re
    import urllib.parse

    def fetch():
        rows = []
        for tok, pkgs in NPM_PACKAGES.items():
            for pkg in pkgs:
                try:
                    j = get_json("https://registry.npmjs.org/" + urllib.parse.quote(pkg, safe="@"))
                except Exception:
                    continue
                for ver, ts in j.get("time", {}).items():
                    m = re.fullmatch(r"(\d+)\.0\.0", ver)
                    if m and int(m.group(1)) >= 1:
                        rows.append({"token": tok, "package": pkg, "version": ver, "t": pd.Timestamp(ts)})
        df = pd.DataFrame(rows)
        df["t"] = pd.to_datetime(df["t"], utc=True)
        return df.sort_values("t").reset_index(drop=True)

    return cached_frame("npm", "major_releases_v1", fetch, ttl=24 * 3600, meta={"url": "https://registry.npmjs.org/"})


SNAPSHOT_SPACES = {  # token -> space de Snapshot
    "AAVE": "aave.eth", "UNI": "uniswapgovernance.eth", "ENS": "ens.eth", "COMP": "comp-vote.eth", "BAL": "balancer.eth",
    "GTC": "gitcoindao.eth", "LDO": "lido-snapshot.eth", "SUSHI": "sushigov.eth", "1INCH": "1inch.eth", "ARB": "arbitrumfoundation.eth",
    "OP": "opcollective.eth", "DYDX": "dydxgov.eth", "APE": "apecoin.eth", "CAKE": "cakevote.eth", "GMX": "gmx.eth",
    "STG": "stgdao.eth", "SNX": "synthetixio.eth", "CRV": "curve.eth", "CVX": "cvx.eth", "SSV": "mainnet.ssvnetwork.eth",
    "YFI": "yearn", "FXS": "frax.eth", "RPL": "rocketpool-dao.eth", "MASK": "masknetwork.eth", "SAFE": "safe.eth",
}
SNAPSHOT_URL = "https://hub.snapshot.org/graphql"


def snapshot_proposals() -> pd.DataFrame:
    """Propuestas cerradas de Snapshot (voter count final conocido en `end`). Columnas: token, space, id, created,
    start, end, votes, scores_total, n_choices, state. Índice posicional; t = end (cuando el turnout final es público)."""
    import requests

    def fetch():
        rows = []
        for tok, space in SNAPSHOT_SPACES.items():
            skip = 0
            while True:
                q = ('{ proposals(first: 1000, skip: %d, where: {space: "%s", state: "closed"}, orderBy: "created", orderDirection: asc)'
                     ' { id created start end votes scores_total choices state } }') % (skip, space)
                for attempt in range(6):
                    r = requests.post(SNAPSHOT_URL, json={"query": q}, headers={"User-Agent": "opentrading-research/round3"}, timeout=60)
                    if r.status_code == 200 and "errors" not in r.json():
                        break
                    time.sleep(3 * (attempt + 1))
                else:
                    break
                lst = r.json()["data"]["proposals"]
                rows += [{"token": tok, "space": space, "id": p["id"], "created": p["created"], "start": p["start"], "end": p["end"],
                          "votes": p["votes"], "scores_total": p["scores_total"], "n_choices": len(p["choices"])} for p in lst]
                if len(lst) < 1000:
                    break
                skip += 1000
                time.sleep(1)
            time.sleep(0.5)
        df = pd.DataFrame(rows)
        for c in ("created", "start", "end"):
            df[c] = pd.to_datetime(df[c], unit="s", utc=True)
        return df.sort_values("end").reset_index(drop=True)

    return cached_frame("snapshot", "proposals_v1", fetch, ttl=24 * 3600, meta={"url": SNAPSHOT_URL})
