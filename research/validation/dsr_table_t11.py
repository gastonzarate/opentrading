"""Tabla de T-11: DSR con la regla v2 (CRITERIO.md §2.1) para la 6, ronda 4, T-8 y débiles de ronda 3.

    python research/validation/dump_trials_round4.py && python research/validation/dsr_table_t11.py

Salida: out/dsr_v2_table.json. Corre desde research/validation/.
"""
import json, math, pandas as pd, sys
sys.path.insert(0, '.')
from dsr import dsr, dsr_from_stats, sr_required, n_effective
df = pd.read_csv('out/trials_round4_is_daily.csv', index_col=0, parse_dates=True)
K4, lab = n_effective(df)
N_R3, N_E6 = 342, 22
K = K4 + N_R3 + N_E6
NB = 137 + N_R3 + N_E6
W = '/Users/gaston/.cache/opentrading_round4/wt/research/round4_hf/out/'
rows = []
e6 = pd.read_csv('out/exploit6_daily_returns.csv', index_col=0, parse_dates=True)['ret']
e6_is = e6.iloc[:len(e6) - 109]
r = dsr(e6_is, K); r.update(name='6 (v6.2, R-OR)', src='serie diaria IS 2019-09-08→2026-08-11'); rows.append(r)
r4 = {}
for f in ['results.json', 'results_4b.json', 'results_4c.json']:
    r4.update(json.load(open(W + f))['hyp'])
for h, v in r4.items():
    c = f"{h}|{tuple(v['best_params'])}"
    r = dsr(df[c], K); r.update(name=f'{h} {tuple(v["best_params"])}', src=f'serie IS ronda 4, clúster {lab[c]}',
                                 dsr_ref_k4=dsr(df[c], K4)['dsr']); rows.append(r)
s = json.load(open('/Users/gaston/orca/workspaces/opentrading/sockeye/research/exploit6/results/e6_simplified.json'))['results']
for k in ['S1_sin_disp', 'S2_sin_dispz', 'R-dz', 'R-AND']:
    sr = s[k]['full']['sharpe']; T = 2530
    p, sr0 = dsr_from_stats(sr / math.sqrt(365), T, K)
    rows.append(dict(name=f'6/{k} (T-8)', T=T, n=K, sr_ann=sr, skew=None, kurt=None, null_max_sr_ann=round(sr0*math.sqrt(365), 3),
                     dsr=round(p, 3), sr_required_ann=round(sr_required(T, K), 3), src='Sharpe ciclo completo (sin serie: skew/curt no aplicados)'))
R3 = {'K2-08': (1.46, '2024-06-20', '2026-03-11'), 'K3-13': (0.74, '2017-10-06', '2026-10-14'), 'K3-24': (0.50, '2019-10-10', '2026-10-28'),
      'K4-17': (0.60, '2021-09-05', '2026-10-28')}
for k, (sr, a, b) in R3.items():
    T = len(pd.date_range(a, b)); p, sr0 = dsr_from_stats(sr / math.sqrt(365), T, K)
    rows.append(dict(name=f'{k} (ronda 3)', T=T, n=K, sr_ann=sr, skew=None, kurt=None, null_max_sr_ann=round(sr0*math.sqrt(365), 3),
                     dsr=round(p, 3), sr_required_ann=round(sr_required(T, K), 3), src='Sharpe neto por tiempo de SUMMARY.md (sin serie)'))
for k in ['K2-01', 'K1-07', 'K2-25']:
    rows.append(dict(name=f'{k} (ronda 3)', n=K, dsr=None, src={'K2-01': 'solo Sharpe por trade (†): sin DSR', 'K1-07': 'feature de vol, sin Sharpe de estrategia', 'K2-25': 'Sharpe neto −3,75'}[k]))
out = dict(rule='CRITERIO.md v2 §2.1', n_bruto=NB, k_round4=K4, n_round3_bruto=N_R3, n_e6_bruto=N_E6, n_used=K, rows=rows)
json.dump(out, open('out/dsr_v2_table.json', 'w'), indent=1, default=str)
for r in rows:
    print(f"{r['name']:28s} T={r.get('T')} SR={r.get('sr_ann')} sk={r.get('skew')} ku={r.get('kurt')} SR0={r.get('null_max_sr_ann')} req={r.get('sr_required_ann')} DSR={r.get('dsr')} refK4={r.get('dsr_ref_k4')}")
print(K4, K, NB)
