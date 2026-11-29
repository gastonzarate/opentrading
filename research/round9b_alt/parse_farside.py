"""Ronda 9b-alt (T-37) A3: parsea la tabla «all data» de Farside (flujos ETF spot BTC, US$ M) a CSV.

La página se baja con el Chrome de la persona (browser_download de Hydra; desde el entorno da 403) a
~/.cache/opentrading_round9b_alt/data/farside_btc_all.html. Salida: farside_btc.csv (date, total).
Los valores son los publicados hoy (Farside corrige días con reporte tardío): ver nota point-in-time en el log.

    ~/.cache/opentrading_round4/venv/bin/python research/round9b_alt/parse_farside.py
"""
import os
from html.parser import HTMLParser

import pandas as pd

D = os.path.expanduser("~/.cache/opentrading_round9b_alt/data")


class _P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables, self.row, self.cell = [], None, None

    def handle_starttag(self, t, a):
        if t == "table":
            self.tables.append([])
        elif t == "tr":
            self.row = []
        elif t in ("td", "th"):
            self.cell = ""

    def handle_endtag(self, t):
        if t in ("td", "th") and self.row is not None and self.cell is not None:
            self.row.append(self.cell.strip())
            self.cell = None
        elif t == "tr" and self.row is not None and self.tables:
            self.tables[-1].append(self.row)
            self.row = None

    def handle_data(self, d):
        if self.cell is not None:
            self.cell += d


def num(x):
    x = x.replace(",", "").strip()
    if x in ("-", ""):
        return float("nan")
    return -float(x[1:-1]) if x.startswith("(") else float(x)


def main():
    p = _P()
    p.feed(open(os.path.join(D, "farside_btc_all.html"), encoding="utf-8").read())
    tab = max(p.tables, key=len)
    head = tab[0]
    assert head[0] == "Date" and head[-1] == "Total", head
    rows = []
    for r in tab[1:]:
        try:
            d = pd.to_datetime(r[0], format="%d %b %Y")
        except ValueError:
            continue  # filas Total/Average/Maximum/Minimum
        rows.append((d, num(r[-1])))
    df = pd.DataFrame(rows, columns=["date", "total"]).set_index("date").sort_index()
    df.to_csv(os.path.join(D, "farside_btc.csv"))
    print(len(df), df.index[0].date(), df.index[-1].date(), df["total"].describe().round(1).to_dict())


if __name__ == "__main__":
    main()
