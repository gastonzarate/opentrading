"""Inv #18 conteo de episodios (sin precios): por aviso de niveles de margen/apalancamiento de USDT-M, símbolos XXXUSDT
citados en el cuerpo y dirección del texto. IS < 2026-06-01. Episodio = (día de anuncio, símbolo)."""
import json, re, datetime as dt, collections
d = json.load(open('data/tier_bodies.json'))
IS = dt.datetime(2026, 6, 1)
rows = []
for c, a in d.items():
    t = dt.datetime.utcfromtimestamp(a['releaseDate'] / 1e3)
    syms = set(re.findall(r'\b([A-Z0-9]{2,15}USDT)\b', a['text'])) - {'USDT'}
    low = a['text'].lower()
    dn = bool(re.search(r'decreas|reduc|lower', low)); up = bool(re.search(r'increas|rais|higher', low))
    rows.append((t, a['title'], syms, dn, up))
for lab, sel in [('IS', lambda r: r[0] < IS), ('OOS', lambda r: r[0] >= IS)]:
    rs = [r for r in rows if sel(r)]
    ep = {(r[0].date(), s) for r in rs for s in r[2]}
    epd = {(r[0].date(), s) for r in rs if r[3] and not r[4] for s in r[2]}
    days = {r[0].date() for r in rs if r[2]}
    yr = collections.Counter(e[0].year for e in ep)
    print(lab, 'avisos', len(rs), 'con símbolos', sum(1 for r in rs if r[2]), 'días', len(days),
          'episodios', len(ep), 'solo-baja', len(epd), 'por año', sorted(yr.items()))
