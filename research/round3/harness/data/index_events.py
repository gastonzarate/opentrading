"""Eventos de rebalanceo de fondos/índices cripto con altas y bajas, compilados a mano de comunicados públicos.

Fuente primaria: comunicados trimestrales de Grayscale (GlobeNewswire; espejos en Yahoo Finance, Nasdaq, AdvFN, Barchart,
Finviz) para GDLC (CoinDesk 5 / Large Cap), DEFG (DeFi), GSC / GSCPxE (Smart Contract) y AI Fund. `avail` = instante de
publicación del comunicado (UTC): el de GlobeNewswire cuando la página lo muestra; si solo hay metadata de un espejo se usa la
hora del espejo (conservador: nunca anterior a la publicación). TODOS los comunicados están redactados en pasado ("Grayscale has
adjusted ... by selling/purchasing"; ponderaciones 'al cierre del día anterior'): la ejecución del fondo PRECEDE al anuncio, de
modo que la ventana [anuncio, ejecución] de la ficha no existe: solo es operable el post-anuncio.

Limitaciones: (1) lista construida desde búsqueda web, no desde un feed: faltan los comunicados 2022-10, 2023-01, 2023-04
(sin altas/bajas conocidas) y 2025-04, 2026-01 (sin altas/bajas en los extractos accesibles); abr-2021 (LINK a GDLC) sin fecha
exacta; (2) los 5 comunicados con 403 (GlobeNewswire/AdvFN) se leyeron por su extracto en buscadores; (3) altas/bajas de
fondos pequeños (GDLC ~USD 0.3-1 B) son flujos modestos.
"""
from __future__ import annotations

import pandas as pd

# (utc, fondo, token Binance, +1 alta / -1 baja, url)
GS = "https://www.globenewswire.com/search/keyword/Grayscale%20Rebalancing"
_E = [
    ("2021-07-02 12:49", "GDLC", "ADA", +1, "https://ca.finance.yahoo.com/news/grayscale-digital-large-cap-fund-124900981.html"),
    ("2021-10-01 21:57", "GDLC", "SOL", +1, "https://finance.yahoo.com/news/grayscale-digital-large-cap-fund-215700744.html"),
    ("2021-10-01 21:57", "GDLC", "UNI", +1, "https://finance.yahoo.com/news/grayscale-digital-large-cap-fund-215700744.html"),
    ("2022-01-03 23:41", "DEFG", "AMP", +1, "https://au.finance.yahoo.com/news/grayscale-defi-fund-grayscale-digital-234100778.html"),
    ("2022-01-03 23:41", "DEFG", "BNT", -1, "https://au.finance.yahoo.com/news/grayscale-defi-fund-grayscale-digital-234100778.html"),
    ("2022-01-03 23:41", "DEFG", "UMA", -1, "https://au.finance.yahoo.com/news/grayscale-defi-fund-grayscale-digital-234100778.html"),
    ("2022-04-06 14:29", "GDLC", "AVAX", +1, "https://cryptobriefing.com/grayscale-rebalances-avalanche-polkadot-cosmos/"),
    ("2022-04-06 14:29", "GDLC", "DOT", +1, "https://cryptobriefing.com/grayscale-rebalances-avalanche-polkadot-cosmos/"),
    ("2022-04-06 14:29", "GSC", "ATOM", +1, "https://cryptobriefing.com/grayscale-rebalances-avalanche-polkadot-cosmos/"),
    ("2022-04-06 14:29", "DEFG", "SUSHI", -1, "https://cryptobriefing.com/grayscale-rebalances-avalanche-polkadot-cosmos/"),
    ("2022-04-06 14:29", "DEFG", "SNX", -1, "https://cryptobriefing.com/grayscale-rebalances-avalanche-polkadot-cosmos/"),
    ("2022-07-08 12:30", "GDLC", "BCH", -1, "https://www.globenewswire.com/en/news-release/2022/07/08/2476578/0/en/"),
    ("2022-07-08 12:30", "GDLC", "LINK", -1, "https://www.globenewswire.com/en/news-release/2022/07/08/2476578/0/en/"),
    ("2022-07-08 12:30", "GDLC", "LTC", -1, "https://www.globenewswire.com/en/news-release/2022/07/08/2476578/0/en/"),
    ("2022-07-08 12:30", "GDLC", "DOT", -1, "https://www.globenewswire.com/en/news-release/2022/07/08/2476578/0/en/"),
    ("2022-07-08 12:30", "GDLC", "UNI", -1, "https://www.globenewswire.com/en/news-release/2022/07/08/2476578/0/en/"),
    ("2024-01-05 21:00", "GDLC", "XRP", +1, "https://coingape.com/xrp-avax-enter-grayscales-large-cap-fund-as-matic-takes-exit/"),
    ("2024-01-05 21:00", "GDLC", "AVAX", +1, "https://coingape.com/xrp-avax-enter-grayscales-large-cap-fund-as-matic-takes-exit/"),
    ("2024-01-05 21:00", "GDLC", "MATIC", -1, "https://www.nasdaq.com/press-release/grayscaler-digital-large-cap-fund-grayscaler-defi-fund-and-grayscaler-smart-6"),
    ("2024-04-04 20:15", "GDLC", "ADA", -1, "https://finance.yahoo.com/news/grayscale-digital-large-cap-fund-201500664.html"),
    ("2024-04-04 20:15", "GSC", "ATOM", -1, "https://finance.yahoo.com/news/grayscale-digital-large-cap-fund-201500664.html"),
    ("2024-07-05 20:15", "GSC", "MATIC", -1, "https://finance.yahoo.com/news/grayscale-digital-large-cap-fund-201500991.html"),
    ("2024-10-04 20:15", "AI", "RENDER", +1, "https://www.globenewswire.com/news-release/2024/10/04/2958510/0/en/Grayscale-Investments-Announces-Rebalancing-of-Multi-Asset-Funds-for-Third-Quarter-2024.html"),
    ("2024-10-04 20:15", "AI", "GRT", +1, "https://www.globenewswire.com/news-release/2024/10/04/2958510/0/en/Grayscale-Investments-Announces-Rebalancing-of-Multi-Asset-Funds-for-Third-Quarter-2024.html"),
    ("2024-10-04 20:15", "AI", "LPT", -1, "https://www.globenewswire.com/news-release/2024/10/04/2958510/0/en/Grayscale-Investments-Announces-Rebalancing-of-Multi-Asset-Funds-for-Third-Quarter-2024.html"),
    ("2025-01-08 21:15", "DEFG", "CRV", +1, "https://www.advfn.com/stock-market/AMEX/GBTC/stock-news/95219135/grayscale-investments-announces-rebalancing-of-mu"),
    ("2025-01-08 21:15", "DEFG", "SNX", -1, "https://www.advfn.com/stock-market/AMEX/GBTC/stock-news/95219135/grayscale-investments-announces-rebalancing-of-mu"),
    ("2025-07-07 20:40", "DEFG", "ONDO", +1, "https://finviz.com/news/97366/grayscale-investments-announces-rebalancing-of-multi-asset-funds-for-second-quarter-2025"),
    ("2025-07-07 20:40", "GSC", "HBAR", +1, "https://finviz.com/news/97366/grayscale-investments-announces-rebalancing-of-multi-asset-funds-for-second-quarter-2025"),
    ("2025-07-07 20:40", "GSC", "DOT", -1, "https://finviz.com/news/97366/grayscale-investments-announces-rebalancing-of-multi-asset-funds-for-second-quarter-2025"),
    ("2025-10-08 20:15", "DEFG", "AERO", +1, "https://www.nasdaq.com/press-release/grayscale-investmentsr-announces-rebalancing-multi-asset-funds-third-quarter-2025"),
    ("2025-10-08 20:15", "DEFG", "MKR", -1, "https://www.nasdaq.com/press-release/grayscale-investmentsr-announces-rebalancing-multi-asset-funds-third-quarter-2025"),
    ("2026-02-05 06:24", "GDLC", "BNB", +1, "https://coincentral.com/bnb-replaces-cardano-in-grayscales-revised-coindesk-5-etf-lineup/"),
    ("2026-02-05 06:24", "GDLC", "ADA", -1, "https://coincentral.com/bnb-replaces-cardano-in-grayscales-revised-coindesk-5-etf-lineup/"),
    ("2026-05-06 20:15", "DEFG", "AERO", -1, "https://finance.yahoo.com/markets/crypto/articles/grayscale-cuts-defi-token-fund-050338871.html"),
    ("2026-08-05 20:15", "GSC", "BNB", +1, "https://www.kucoin.com/news/flash/grayscale-q2-rebalance-gsc-adds-bnb-ai-fund-removes-near-defi-fund-sells-uni"),
    ("2026-08-05 20:15", "AI", "NEAR", -1, "https://www.kucoin.com/news/flash/grayscale-q2-rebalance-gsc-adds-bnb-ai-fund-removes-near-defi-fund-sells-uni"),
]


def grayscale() -> pd.DataFrame:
    df = pd.DataFrame(_E, columns=["avail", "fund", "key", "sign", "url"])
    df["avail"] = pd.to_datetime(df["avail"]).dt.tz_localize("UTC").dt.as_unit("ns")
    return df
