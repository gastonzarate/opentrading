"""Familia Investigación #26b · volumen diario de noticias por token en GDELT DOC 2.0 (sin key), solo para CONTAR episodios antes de pre-registrar.
Fuente: https://api.gdeltproject.org/api/v2/doc/doc?mode=timelinevolraw (artículos por día que matchean la consulta y total de artículos del día `norm`).
Una sola llamada por token 2020-01-01 → 2026-11-30 (GDELT devuelve resolución diaria en ese rango; probado 2026-11-30 13:08).
GDELT pide ≤ 1 request cada 5 s, pero con ráfagas devuelve 429 por minutos: se esperan 30 s entre llamadas y 60 s más por reintento.
Consulta = "<nombre>" + crypto (evita nombres ambiguos como NEAR, LINK, OP). Guarda data/{ASSET}.json = {fecha: artículos}.
Uso: python3 research/inv26_news/fetch_gdelt.py → data/DONE_FETCH al terminar."""
import json, pathlib, time, urllib.parse, urllib.request

HERE = pathlib.Path(__file__).parent
OUT = HERE / "data"
OUT.mkdir(parents=True, exist_ok=True)
NAMES = {
    "ETH": "ethereum", "SOL": "solana", "XRP": "xrp", "DOGE": "dogecoin", "BNB": "bnb",
    "ADA": "cardano", "AVAX": "avalanche", "LINK": "chainlink", "DOT": "polkadot", "LTC": "litecoin",
    "BCH": "bitcoin cash", "SHIB": "shiba inu", "MATIC": "polygon", "NEAR": "near protocol", "FIL": "filecoin",
    "ARB": "arbitrum", "OP": "optimism", "SUI": "sui", "TIA": "celestia", "WLD": "worldcoin",
    "UNI": "uniswap", "INJ": "injective", "AAVE": "aave", "PEPE": "pepe", "TRX": "tron",
    "ATOM": "cosmos", "APT": "aptos", "ETC": "ethereum classic", "XLM": "stellar", "TON": "toncoin",
    "ORDI": "ordinals", "RNDR": "render", "TAO": "bittensor", "ENA": "ethena", "WIF": "dogwifhat",
    "LUNA": "terra luna", "HBAR": "hedera", "ALGO": "algorand", "SAND": "sandbox", "MKR": "makerdao",
}
URL = "https://api.gdeltproject.org/api/v2/doc/doc?query={q}&mode=timelinevolraw&format=json&startdatetime=20200101000000&enddatetime=20261130000000"


def get(q):
    for k in range(5):
        time.sleep(30 + 60 * k)
        try:
            with urllib.request.urlopen(urllib.request.Request(URL.format(q=urllib.parse.quote(q)), headers={"User-Agent": "curl/8.7.1"}), timeout=90) as r:
                txt = r.read().decode()
            d = json.loads(txt)
            assert d["query_details"]["date_resolution"] == "day"
            return {p["date"][:8]: [p["value"], p["norm"]] for p in d["timeline"][0]["data"]} if d.get("timeline") else {}
        except Exception:
            continue
    return None


def main():
    for a, n in NAMES.items():
        f = OUT / f"{a}.json"
        if f.exists() and not json.loads(f.read_text()).get("missing_years") and "v2" in json.loads(f.read_text()):
            continue
        q = f'"{n}" crypto' if " " in n else f"{n} crypto"
        d = get(q)
        miss = [] if d is not None else ["all"]
        rows = d or {}
        f.write_text(json.dumps({"v2": 1, "query": q, "missing_years": miss, "daily": rows}))  # daily: fecha -> [artículos, total del día]
        print(a, len(rows), miss, flush=True)
    (OUT / "DONE_FETCH").write_text("ok")


if __name__ == "__main__":
    main()
