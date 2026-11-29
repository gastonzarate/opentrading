"""Genera la tabla de las 100 hipótesis de research/round3/SUMMARY.md a partir de results/K*.json.

Las etiquetas finales (LABEL), el estado de revisión (REV) y las réplicas (REPL) salen de review/REVIEW-LOG.md y de las
decisiones del TL registradas allí. Uso: python review/build_summary.py > /tmp/table.md
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
RES = ROOT / "results"
ICON = {"EDGE": "✅", "DÉBIL-REAL": "🟡", "REFUTADA": "❌", "DATA-GATED": "⛔", "RESEARCH-ONLY": "🔬"}
PER_TRADE = {"K2-01", "K2-06", "K2-08", "K2-11", "K2-12", "K2-13", "K2-17", "K2-20", "K2-23", "K3-19", "K4-24", "K4-25"}
PENDING = {
    "K1-08": ("Gamma exposure de dealers (GEX) por strike", "T2", "PENDIENTE Tardis (cuota agotada, HTTP 429): segundo pase en PR aparte"),
    "K3-01": ("Max-pain / OI pin drift pre-expiry (Deribit, OI por strike)", "T2", "PENDIENTE Tardis (cuota agotada, HTTP 429): segundo pase en PR aparte"),
}
LABEL = {
    "K1-04": "por falta de potencia (horas z>2: BTC n=7, ETH n=4); re-test con Tardis pendiente",
    "K1-05": "por falta de potencia; re-test con Tardis pendiente",
    "K1-06": "signo invertido (p=0.047 en contra del mecanismo)",
    "K1-07": "feature de vol para sizing; la señal más fuerte de la ronda",
    "K1-15": "PROXY top-N (100 wallets, snapshot único del leaderboard)",
    "K1-17": "IC de la fase 0 no representativo (ETH); BTC null",
    "K1-18": "reversión horaria genérica: el placebo 04/12/20 UTC da igual o más",
    "K1-21": "redundante con el nivel de funding",
    "K1-25": "PROXY top-N (snapshot único del leaderboard)",
    "K2-01": "no sobrevive el control por vol (CAR/vol p=0.088); familia «token recién listado/deslistado cae»",
    "K2-02": "por falta de potencia (n=12 vs cohorte ±20 d; crudo n=73, p=0.14); sesgo de supervivencia en venues alternos",
    "K2-03": "por falta de potencia (n=33 mantenimientos únicos)",
    "K2-04": "por falta de potencia (n=17 incidentes; la API retiene 50)",
    "K2-08": "retorno simple −15.9 % (la métrica muestra el log); exceso sobre listados ordinarios del mismo mes no significativo (−9.4 pp, p=0.17); P&L no significativo, cola de squeeze",
    "K2-09": "cobertura parcial (7 exchanges, sin Binance ni Bybit; cold/hot heurístico); redundante con la persistencia de vol (HAR)",
    "K2-11": "PENDIENTE: entrega de T5 (P&L en el perp) y re-corrida independiente de R",
    "K2-12": "anuncio de Grayscale posterior a la ejecución (ventana de la ficha no operable)",
    "K2-13": "por falta de potencia (n=10 racimos)",
    "K2-14": "requiere API key de CoinMarketCal",
    "K2-15": "sin histórico público de atestaciones con fecha",
    "K2-16": "por falta de potencia (n=13, solo Ethereum L1)",
    "K2-17": "por falta de potencia (n=6), PROXY curado a mano",
    "K2-18": "null también solo en horario hábil 06:00–17:30 ET (p=0.22)",
    "K2-21": "solo aparece en ventanas solapadas",
    "K2-23": "fechado crt.sh con ANTEDATE_LAG 2D",
    "K2-25": "timing feature: específico del reloj de settlement (p=0.002 vs 45 slots), neto −6.4 bp",
    "K3-05": "el DVOL sí cae tras el expiry mensual, pero no hay carry operable",
    "K3-11": "signo invertido",
    "K3-12": "72 reuniones (FOMC del 2026-10-28 fuera)",
    "K3-13": "reversión genérica de las 08:30 ET (no específica del dato)",
    "K3-16": "por falta de potencia (2 colisiones)",
    "K3-19": "anuncio de Grayscale posterior a la ejecución",
    "K3-22": "signo invertido",
    "K3-24": "parcial vs nivel de funding −0.023 (p=0.045); decae OOS",
    "K4-01": "PROXY top-N (prestatarios ≥5M, point-in-time)",
    "K4-02": "IC de la fase 0 no representativo (media de 8 fases 0.016)",
    "K4-04": "por falta de potencia (n=4 días con déficit >1k USD; DeficitCreated desde 2025-02)",
    "K4-05": "signo invertido; reversión intrahoraria genérica",
    "K4-06": "concentración mecánica: las liquidaciones se habilitan con el update del oráculo; descriptivo",
    "K4-09": "signo invertido",
    "K4-11": "sin histórico público de puntos",
    "K4-14": "por falta de potencia (n=4 pausas de OP Stack)",
    "K4-16": "por falta de potencia (n=10 caídas del secuenciador); acción sub-minuto",
    "K4-17": "Sharpe por tiempo 0.60 (coverage 0.56); sesgo de supervivencia declarado",
    "K4-21": "solo aparece en ventanas solapadas",
    "K4-23": "mitad GMX ❌ (cap poco vinculante); mitad Hyperliquid ⛔",
    "K4-24": "por falta de potencia (n=16)",
    "K4-25": "por falta de potencia (n=11)",
}
RERUN = {  # re-corrida independiente de R (script en review/)
    "K1-07": "K1-07_rerun.py", "K1-17": "K1-17_rerun.py", "K1-21": "K1-21_check.py", "K2-08": "K2-08_preaudit.py + K2-08_reconcile.py",
    "K2-09": "K2-09_check.py", "K2-11": "K2-11_preaudit.py (pre-auditoría)", "K3-05": "K3-05_dvol_rerun.py", "K3-07": "K3-07_rerun.py",
    "K3-12": "K3-12_rerun.py", "K3-13": "K3-13_rerun.py + K3-13_reconcile.py", "K3-24": "T1_rerun.py", "K2-25": "T1_rerun.py",
    "K4-17": "T4_rerun.py + K4-17_sharpe_reconcile.py", "K4-05": "T4_rerun.py",
}
SAMPLE = {  # muestra del 10 % de ❌
    "K1-01": "sample_T1_rerun.py", "K1-03": "sample_T1_rerun.py", "K1-09": "sample_T2b_rerun.py", "K1-15": "sample_K1-15_rerun.py",
    "K1-16": "sample_T2T3_rerun.py", "K3-04": "sample_T2T3_rerun.py", "K3-16": "sample_T2T3_rerun.py", "K2-03": "sample_K2-03_rerun.py",
    "K2-07": "sample_K2-07_rerun.py", "K2-13": "sample_K2-13_rerun.py", "K2-20": "sample_T3support_rerun.py",
    "K4-01": "sample_K4-01_T4_rerun.py", "K4-02": "sample_T4_rerun.py", "K4-03": "sample_T4_rerun.py",
}
REPL = {
    "K2-06": "T3 (Governor on-chain, ❌)", "K2-08": "T3 (todos los Will List, −8.1 %)", "K2-09": "T3 (etiquetas Cold/Hot, ⛔)",
    "K2-10": "T3 (solo USDC, ❌)", "K2-11": "T3 (spot ≥30 d, p=0.067)", "K2-16": "T5 (ETH+BCH, ❌)", "K4-04": "T4 (n=0)",
    "K2-20": "T5", "K2-24": "T5", "K4-01": "T1", "K4-24": "T4", "K4-25": "T4",
}


def fmt(x, nd=3):
    if x is None:
        return "—"
    return f"{x:.{nd}g}" if abs(x) < 1e-3 and x != 0 else f"{x:.{nd}f}".rstrip("0").rstrip(".") if isinstance(x, float) else str(x)


def metric(d):
    p = d.get("primary") or {}
    k = p.get("kind")
    if k == "continuous":
        ic = p.get("ic_nonoverlap")
        return f"IC {fmt(ic)} (n={p.get('n_nonoverlap', '—')}, {p.get('horizon', '')})" if ic is not None else (p.get("variant") or "—")
    if k == "event":
        car = p.get("mean_car")
        if car is None:
            return f"n={p.get('n_events', '—')}, sin métrica"
        pl = p.get("placebo_mean")
        return f"CAR {car * 100:+.2f} %" + (f" vs {pl * 100:+.2f} %" if pl is not None else "") + f" (n={p.get('n_events')})"
    return "—"


def main():
    rows = []
    for g in range(1, 5):
        for i in range(1, 26):
            hid = f"K{g}-{i:02d}"
            f = RES / f"{hid}.json"
            if not f.exists():
                t, tester, lab = PENDING.get(hid, ("?", "?", "PENDIENTE"))
                rows.append(f"| {hid} | {t} | {tester} | ⏳ {lab} | — | — | — | pendiente |")
                continue
            d = json.load(open(f))
            v = d["verdict"]
            icon = ICON.get(v, v)
            lab = LABEL.get(hid, "")
            if hid == "K2-11":
                verdict = "⏳ " + lab + " (hoy ✅ provisional de T5)"
            else:
                verdict = f"{icon} {v}" + (f": {lab}" if lab else "")
            p = (d.get("checks") or {}).get("p")
            sh = (d.get("primary") or {}).get("sharpe")
            if hid == "K2-08":
                sh_s = "1.46 (por tiempo, con funding y slippage)"
            elif sh is None:
                sh_s = "—"
            else:
                sh_s = f"{sh:.2f}" + ("†" if hid in PER_TRADE else "")
            rev = "re-corrida R: " + RERUN[hid] if hid in RERUN else ("muestra 10 %: " + SAMPLE[hid] if hid in SAMPLE else "auditada")
            if hid in REPL:
                rev += f"; réplica {REPL[hid]}"
            title = (d.get("title") or "").replace("|", "/")
            tester = (d.get("tester") or "").replace("|", "/")
            rows.append(f"| [{hid}](results/{hid}.json) | {title} | {tester} | {verdict} | {metric(d)} | {fmt(p) if p is not None else '—'} | {sh_s} | {rev} |")
    print("| ID | Hipótesis | Tester oficial | Veredicto final | Métrica primaria | p | Sharpe neto | Revisión |")
    print("|---|---|---|---|---|---|---|---|")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
