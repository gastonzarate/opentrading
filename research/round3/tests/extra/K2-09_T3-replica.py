"""K2-09 — Reaprovisionamiento cold→hot de wallets de exchanges. DATA-GATED (apoyo a T5): ver attempts."""
# RÉPLICA no oficial (T3 / apoyo a T5): el veredicto oficial de esta hipótesis es de otro tester (ver results/extra/*_T3-replica.json).
# Re-correr este script escribiría results/<ID>.json (oficial); no hacerlo sin cambiar el destino.
import _t3 as t

t.verdict.write_data_gated("K2-09", "Exchange Wallet-Label Cold-to-Hot Reshuffle Timing", attempts=[
    {"source": "dawsbot/eth-labels (v1) accounts.csv — etiquetas cold/hot", "url": "https://raw.githubusercontent.com/dawsbot/eth-labels/v1/data/csv/accounts.csv",
     "result": "144 378 cuentas de Ethereum; etiquetas explícitas 'Cold' y 'Hot' solo para Coinbase (21 cold / 79 hot), Kraken (3/4), Bitfinex (1/1), Gemini (1/0) y Bitget (0/4). Binance, OKX, Bybit, KuCoin y HTX no tienen wallets frías etiquetadas (solo hot), por lo que el par cold→hot no se puede formar para los exchanges grandes.", "price": "gratis"},
    {"source": "BigQuery crypto_ethereum.transactions (ETH nativo) con los pares etiquetados", "url": "https://console.cloud.google.com/bigquery?p=bigquery-public-data&d=crypto_ethereum&t=transactions",
     "result": "dry-run 4.4 GB, ejecutada: 39 transferencias cold→hot en total entre 2018 y 2026 (varias de 150 000 ETH idénticas entre las mismas wallets: migraciones, no reaprovisionamiento recurrente) y varias de polvo (<0.001 ETH). Serie diaria sin cadencia; n útil < 40, sin potencia para IC contra volatilidad.", "price": "dentro del cupo de 50 GB (consumo ~4.4 GB)"},
    {"source": "BigQuery crypto_ethereum.token_transfers (USDT/USDC entre pares cold→hot)", "url": "https://console.cloud.google.com/bigquery?p=bigquery-public-data&d=crypto_ethereum&t=token_transfers",
     "result": "dry-run 642.8 GB para 2018→2026 con filtro de direcciones; supera el cupo de 50 GB del tester (y el tope total de 1 TB casi lo agota). No se ejecutó.", "price": "requeriría ~13x el cupo asignado"},
    {"source": "Listados de wallets de exchanges con tipo cold/hot (Arkham/Nansen/Etherscan labels)", "url": "https://etherscan.io/labelcloud",
     "result": "etiquetas con tipo cold/hot de Binance/OKX solo en servicios con login o de pago (Arkham, Nansen); Etherscan no publica CSV", "price": "Nansen/Arkham: planes de pago (sin precio público verificado)"}],
    tester="T3 (apoyo a T5)",
    notes="Sin etiquetas cold/hot de los exchanges grandes y con n<40 transferencias nativas, no hay serie para correlacionar con volatilidad. Desbloqueo: lista curada de wallets frías de Binance/OKX/Bybit (licencia de etiquetas) y ampliar el cupo de BigQuery o usar un indexador de transfers por dirección.")
print("K2-09 DATA-GATED")
