"""Inv #7 datos, paso 2: de data/proposals.json arma los episodios según PREREG_INV7_governance.md. Sin precios.
Propuesta en alcance: título con palabra de flujo de caja/oferta (KW), sin palabra de rutina (RUT), votes ≥ 100, aprobada
(opción ganadora = sí/for/approve). Episodio = (token, día UTC del cierre de la votación); t0 = fin de la votación.
Salida: data/events.json (mismo formato que Inv #6: ts en ms, syms)."""
import collections, datetime as dt, json, os, re

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
KW = re.compile(r'fee switch|protocol fee|fee activation|activate fees|buyback|buy-back|buy back|burn|revenue shar|emission|'
                r'inflation|tokenomics|staking reward|fee distribution|distribute fees|fee sharing|value accrual', re.I)
RUT = re.compile(r'weekly|monthly|gauge|epoch', re.I)
YES = re.compile(r'^\s*(yes|for|yae|yay|aye|approve|accept|in favou?r|support|adopt|enable|activate)', re.I)
P = {p['id']: p for p in json.load(open(os.path.join(OUT, 'proposals.json')))}.values()
skip = collections.Counter()
ep = {}
for p in P:
    t = p['title']
    if not KW.search(t):
        continue
    if RUT.search(t):
        skip['rutina'] += 1; continue
    if (p.get('votes') or 0) < 100:
        skip['votos<100'] += 1; continue
    sc, ch = p.get('scores') or [], p.get('choices') or []
    if not sc or not ch or len(sc) != len(ch) or not YES.match(ch[max(range(len(sc)), key=lambda i: sc[i])]):
        skip['no_aprobada'] += 1; continue
    k = (p['token'], p['end'] // 86400)
    e = ep.setdefault(k, dict(code=p['id'], title=t, ts=p['end'] * 1000, eff=None, syms=[p['token'] + 'USDT'], n=0))
    e['ts'] = max(e['ts'], p['end'] * 1000); e['n'] += 1
ev = sorted(ep.values(), key=lambda e: e['ts'])
json.dump(ev, open(os.path.join(OUT, 'events.json'), 'w'), indent=0)
f = lambda e: dt.datetime.fromtimestamp(e['ts'] / 1000, dt.UTC)
print(json.dumps(dict(propuestas=len(P), episodios=len(ev), omitidas=skip,
                      is_=sum(f(e) < dt.datetime(2026, 6, 1, tzinfo=dt.UTC) for e in ev),
                      por_token=collections.Counter(e['syms'][0] for e in ev).most_common()), indent=1))
