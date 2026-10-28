"""K2-12 — Index-Rebalance Anticipation (CoinDesk/CMC indices).

DATA-GATED. Para el event-study se necesitan, por cada rebalanceo: fecha de anuncio, fecha de ejecución y el listado
de altas/bajas. Ninguna fuente gratuita ni de trial los entrega con fecha (ver intentos abajo). Lo más cercano fue
reconstruir constituyentes de Bitwise 10 desde snapshots de Wayback: ~8 cambios entre 2022-05 y 2024-01, sin fecha exacta
(huecos de 1-4 meses) y casi todos oscilaciones en el último puesto del índice, así que ni siquiera con fechas habría power.
Pendiente de decisión del TL: licencia de CoinDesk Indices / CF Benchmarks (precio no público).
Se puede recolectar hacia adelante (forward-collect) desde hoy con un scraper diario de los holdings.
"""
import _t3 as t

t.verdict.write_data_gated("K2-12", "Index-Rebalance Anticipation (CoinDesk/CMC indices)", attempts=t.INDEX_ATTEMPTS, tester=t.TESTER,
    notes="Sin fechas de anuncio/ejecución de rebalanceos de índices cripto en fuentes gratuitas o de trial. Vendor candidato: CoinDesk Indices / CF Benchmarks (licencia). Alternativa: forward-collect diario de holdings de BITW/ETF.")
print("K2-12 DATA-GATED")
