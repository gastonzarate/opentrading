"""Intentos de conseguir historia densa de Hyperliquid (posiciones por wallet, OI, caps). Compartido por K1-15, K1-25, K4-23(HL)."""
import requests


def probe():
    out = []
    try:
        r = requests.post("https://api.hyperliquid.xyz/info", json={"type": "metaAndAssetCtxs"}, timeout=30)
        d = r.json()
        ctx = d[1][0]
        out.append({"source": "Hyperliquid info API metaAndAssetCtxs (gratis)", "url": "https://api.hyperliquid.xyz/info",
                    "result": f"HTTP {r.status_code}: SOLO snapshot actual (campos {sorted(ctx)}); sin parámetro de tiempo => sin historial de OI/leverage", "price": "gratis"})
    except Exception as e:  # noqa: BLE001
        out.append({"source": "Hyperliquid info API metaAndAssetCtxs", "url": "https://api.hyperliquid.xyz/info", "result": f"error {e}", "price": "gratis"})
    try:
        r = requests.post("https://api.hyperliquid.xyz/info", json={"type": "clearinghouseState", "user": "0x0000000000000000000000000000000000000000"}, timeout=30)
        out.append({"source": "Hyperliquid info API clearinghouseState por wallet (gratis)", "url": "https://api.hyperliquid.xyz/info",
                    "result": f"HTTP {r.status_code}: snapshot por wallet, sin lista de wallets ni histórico; agregar todo el universo y repetirlo en el tiempo = forward-collect (no backtest)", "price": "gratis"})
    except Exception as e:  # noqa: BLE001
        out.append({"source": "Hyperliquid clearinghouseState", "url": "https://api.hyperliquid.xyz/info", "result": f"error {e}", "price": "gratis"})
    r = requests.get("https://hyperliquid-archive.s3.amazonaws.com/asset_ctxs/20240101.csv.lz4", timeout=30)
    out.append({"source": "Hyperliquid S3 archive asset_ctxs (OI diario por activo)", "url": "https://hyperliquid-archive.s3.amazonaws.com/asset_ctxs/20240101.csv.lz4",
                "result": f"HTTP {r.status_code} anónimo: bucket requester-pays, exige credenciales AWS propias (las del equipo no son válidas: InvalidClientTokenId); además no contiene posiciones por wallet",
                "price": "requester-pays (egreso AWS, centavos por archivo de asset_ctxs; fills ~1 GiB/día)"})
    r = requests.get("https://stats-data.hyperliquid.xyz/Mainnet/leaderboard", timeout=120, stream=True)
    out.append({"source": "stats-data.hyperliquid.xyz leaderboard (gratis)", "url": "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard",
                "result": f"HTTP {r.status_code}: PnL/volumen acumulado por wallet en snapshot actual; sin posiciones, OI ni margen", "price": "gratis"})
    r.close()
    out += [
        {"source": "0xArchive (OI, posiciones públicas, liquidaciones)", "url": "https://0xarchive.io/",
         "result": "plan Free = últimos 30 días rodantes; archivo completo desde plan Build", "price": "Build USD 49/mes (Free USD 0, solo 30 días)"},
        {"source": "Dwellir Hyperliquid historical (S3 node data, Index API)", "url": "https://www.dwellir.com/docs/hyperliquid/historical-data",
         "result": "fills/blocks/ABCI state por cotización; Index API desde plan Developer", "price": "desde USD 49/mes; S3 archive por cotización"},
        {"source": "hyperextend.xyz (OI 1 min, pay-per-request x402)", "url": "https://hyperextend.xyz/",
         "result": "pago por request en USDC; cobertura histórica no verificada", "price": "pay-per-request USDC"},
        {"source": "HyperReplay / bond-labs-dev/hyperliquid-data / c-i/hyperliquid-historical (repos GitHub)", "url": "https://github.com/ConejoCapital/HyperReplay",
         "result": "herramientas que leen el mismo S3 requester-pays; no incluyen datos", "price": "egreso AWS"},
    ]
    return out
