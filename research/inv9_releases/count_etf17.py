"""Familia 17 (T-65): conteo de días extremos de flujo neto de ETF spot BTC (Farside).

Cuenta en IS (hasta 2026-05-31) los días con |flujo_t / σ60| >= k, donde σ60 es el
desvío poblacional de los 60 días hábiles previos (sin incluir t), y los agrupa en
episodios independientes (> 5 días corridos desde el episodio anterior).
No mira precios. Dato: farside_btc.csv de la ronda 9b-alt (research/round9b_alt/parse_farside.py).

Uso: python3 count_etf17.py [ruta_csv]
"""
import csv
import datetime as dt
import os
import statistics as st
import sys

CSV = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser(
    "~/.cache/opentrading_round9b_alt/data/farside_btc.csv")
IS_END = dt.date(2026, 5, 31)
GAP_DAYS = 5


def main():
    rows = []
    with open(CSV) as fh:
        for r in csv.DictReader(fh):
            if r["total"] not in ("", "-"):
                rows.append((dt.date.fromisoformat(r["date"]), float(r["total"])))
    for k in (1.5, 2.0):
        raw, last, by_year = 0, None, {}
        for i in range(60, len(rows)):
            d, f = rows[i]
            if d > IS_END:
                break
            s = st.pstdev([x for _, x in rows[i - 60:i]])
            if s > 0 and abs(f) / s >= k:
                raw += 1
                if last is None or (d - last).days > GAP_DAYS:
                    last = d
                    by_year[d.year] = by_year.get(d.year, 0) + 1
        print(f"k={k}: días {raw}, episodios independientes {sum(by_year.values())}, por año {by_year}")
    print(f"días con dato {len(rows)}, primer día con σ60 {rows[60][0]}")


if __name__ == "__main__":
    main()
