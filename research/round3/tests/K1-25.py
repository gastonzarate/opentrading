"""K1-25 — Convexidad de liquidación: leverage efectivo agregado en Hyperliquid. DATA-GATED.

Ficha: docs/research/round3/k1-derivados.md §K1-25.
Requiere notional y margen agregados por activo en el tiempo (clearinghouseState de todas las wallets). Ninguna fuente gratuita publica ese histórico.
La API pública de Hyperliquid solo da snapshot actual; el histórico denso (S3 archive, 0xArchive, Dwellir) es de
pago o requester-pays. No se compra nada: se reporta al TL vendor, cobertura y precio (results/T2.md).
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _hl_gate import probe  # noqa: E402

from harness import verdict  # noqa: E402

doc = verdict.write_data_gated("K1-25", "Convexidad de liquidación: leverage efectivo agregado en Hyperliquid", attempts=probe(), tester="T2",
    notes="Requiere notional y margen agregados por activo en el tiempo (clearinghouseState de todas las wallets). Ninguna fuente gratuita publica ese histórico. Alternativa viable con aprobación: 0xArchive plan Build (USD 49/mes) o export Parquet por cotización; o forward-collect propio de clearinghouseState (sin backtest hasta acumular meses).")
print(doc["verdict"])
