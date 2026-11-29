"""Tests de la batería con datos sintéticos: señal conocida -> se detecta; ruido -> p alto;
look-ahead deliberado -> se detecta (sonda) o se evita (alineación por available_at)."""
import numpy as np
import pandas as pd
import pytest

from harness import align, battery, pnl, stats, verdict


def _ar1(n, phi, rng):
    z = np.zeros(n)
    e = rng.standard_normal(n) * np.sqrt(1 - phi ** 2)
    for i in range(1, n):
        z[i] = phi * z[i - 1] + e[i]
    return z


def _market(n=2000, b=0.003, phi=0.9, seed=1, freq="1D"):
    """close indexado por fin de vela; z_t conocida en t; r(t->t+1) = b*z_t + ruido."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2018-01-02", periods=n, freq=freq, tz="UTC")
    z = _ar1(n, phi, rng)
    r = np.zeros(n)
    r[1:] = b * z[:-1] + 0.02 * rng.standard_normal(n - 1)
    close = pd.Series(100 * np.exp(np.cumsum(r)), index=idx)
    return close, pd.Series(z, index=idx), r


def test_known_signal_detected():
    close, z, _ = _market()
    res = battery.continuous(z, close, ["1D", "7D"], expected_sign=1, n_perm=1000,
                             rule=lambda s: np.sign(s), regime_ma=50)
    h = res["horizons"]["1D"]
    assert h["ic_nonoverlap"] > 0.08
    assert h["p_perm"] < 0.01
    assert np.sign(h["oos"]["oos_ic"]) == 1
    assert h["partial"]["ic"] > 0.08  # vol realizada no explica la señal
    assert res["pnl"]["total"] > 0
    v, reasons, _ = verdict.auto_verdict(res, n_variants=1)
    assert v == verdict.EDGE, reasons


def test_inverted_sign_is_refuted():
    close, z, _ = _market()
    res = battery.continuous(z, close, ["1D"], expected_sign=-1, n_perm=500)
    v, reasons, _ = verdict.auto_verdict(res)
    assert v == verdict.REFUTED and "INVERTIDO" in reasons[0]


def test_noise_gives_high_p():
    close, _, _ = _market(b=0.0, seed=7)
    noise = pd.Series(_ar1(len(close), 0.9, np.random.default_rng(99)), index=close.index)
    res = battery.continuous(noise, close, ["1D", "7D"], expected_sign=1, n_perm=1000, rule=np.sign)
    for h in ("1D", "7D"):
        assert res["horizons"][h]["p_perm"] > 0.05
    v, _, _ = verdict.auto_verdict(res, n_variants=2)
    assert v == verdict.REFUTED


def test_block_permutation_is_conservative_for_persistent_series():
    """Dos AR(1) muy persistentes e independientes: el IC solapado engaña; el no solapado con
    permutación por bloques no debe rechazar más que ~el nivel nominal."""
    rejections = 0
    for seed in range(20):
        rng = np.random.default_rng(seed)
        idx = pd.date_range("2018-01-01", periods=1500, freq="1D", tz="UTC")
        sig = pd.Series(_ar1(1500, 0.98, rng), index=idx)
        close = pd.Series(100 * np.exp(np.cumsum(0.02 * rng.standard_normal(1500))), index=idx)
        h = battery.continuous(sig, close, ["7D"], expected_sign=1, n_perm=400, seed=seed)["horizons"]["7D"]
        rejections += h["p_perm"] < 0.05
    assert rejections <= 3


def test_lookahead_misstamped_signal_is_flagged():
    close, _, r = _market(b=0.0, seed=3)
    # Fuga: el retorno de la PRÓXIMA barra estampado como conocido ya en t.
    leak = pd.Series(np.r_[r[1:], np.nan] + 0.005 * np.random.default_rng(0).standard_normal(len(r)), index=close.index)
    res = battery.continuous(leak, close, ["1D"], expected_sign=1, n_perm=200)
    assert res["horizons"]["1D"]["ic_nonoverlap"] > 0.5
    assert res["lookahead_probe"]["suspicious"]
    assert verdict.summarize(res)["lookahead_suspicious"] is True


def test_lookahead_correct_stamp_is_avoided():
    close, _, r = _market(b=0.0, seed=3)
    # Mismo dato, estampado cuando realmente se conoce (fin de la barra siguiente): sin fuga.
    val = pd.Series(r[1:], index=close.index[1:])
    res = battery.continuous(val, close, ["1D"], expected_sign=1, n_perm=500)
    h = res["horizons"]["1D"]
    assert abs(h["ic_nonoverlap"]) < 0.08 and h["p_perm"] > 0.05
    assert not res["lookahead_probe"]["suspicious"]


def test_asof_never_uses_future():
    s = pd.Series([1.0, 2.0], index=pd.to_datetime(["2024-01-01 10:00", "2024-01-02 10:00"], utc=True))
    at = pd.to_datetime(["2024-01-01 09:59", "2024-01-01 10:00", "2024-01-02 09:59", "2024-01-02 10:00"], utc=True)
    out = align.asof(s, at)
    assert np.isnan(out.iloc[0]) and out.tolist()[1:] == [1.0, 1.0, 2.0]
    assert np.isnan(align.asof(s, at[-1:] + pd.Timedelta("3D"), max_age="2D").iloc[0])


def test_decision_times_first_bar_after_publication():
    bars = pd.date_range("2024-01-01", periods=10, freq="1D", tz="UTC")
    pub = pd.to_datetime(["2024-01-02 20:30", "2024-01-05 00:00"], utc=True)
    d = align.decision_times(pub, bars)
    assert list(d) == [pd.Timestamp("2024-01-03", tz="UTC"), pd.Timestamp("2024-01-05", tz="UTC")]


def test_nonoverlap_mask():
    t = pd.date_range("2024-01-01", periods=30, freq="1D", tz="UTC")
    m = align.nonoverlap_mask(t, "7D")
    assert list(np.flatnonzero(m)) == [0, 7, 14, 21, 28]
    assert len(align.nonoverlap_offsets(t, "7D")) == 7


def test_forward_return_nan_beyond_data():
    close = pd.Series([100.0, 110.0, 121.0], index=pd.date_range("2024-01-01", periods=3, freq="1D", tz="UTC"))
    fr = align.forward_return(close, close.index, "1D")
    assert fr.iloc[0] == pytest.approx(np.log(1.1)) and np.isnan(fr.iloc[-1])


def test_partial_ic_removes_vol_proxy():
    rng = np.random.default_rng(5)
    v = rng.standard_normal(3000)
    x = v + 0.1 * rng.standard_normal(3000)  # la "señal" es la vol disfrazada
    y = v + rng.standard_normal(3000)
    raw = stats.spearman(x, y)
    part = stats.partial_spearman(x, y, v[:, None])["ic"]
    assert raw > 0.4 and abs(part) < 0.1


def test_event_study_detects_pre_event_drift_and_null():
    rng = np.random.default_rng(11)
    n = 24 * 365 * 3
    idx = pd.date_range("2019-01-01", periods=n, freq="1h", tz="UTC")
    events = pd.date_range("2019-02-06 19:00", periods=60, freq="17D", tz="UTC")
    base = 0.005 * rng.standard_normal(n)
    drift = np.zeros(n)
    pos = idx.searchsorted(events)
    for p in pos:
        drift[p - 23:p + 1] += 0.015 / 24  # +1.5 % repartido en las 24 h previas
    close_drift = pd.Series(100 * np.exp(np.cumsum(base + drift)), index=idx)
    close_null = pd.Series(100 * np.exp(np.cumsum(base)), index=idx)
    r1 = battery.event(close_drift, events, "-24h", "0h", expected_sign=1, n_placebo=1000)
    r0 = battery.event(close_null, events, "-24h", "0h", expected_sign=1, n_placebo=1000)
    assert r1["p_placebo"] < 0.01 and r1["mean"] > 0.005
    assert r1["vol_normalized"]["p_placebo"] < 0.05
    assert r0["p_placebo"] > 0.05
    assert verdict.auto_verdict(r0)[0] == verdict.REFUTED
    assert r1["pnl"]["n_trades"] == 60


def test_pnl_costs_and_funding_math():
    idx = pd.date_range("2024-01-01", periods=3, freq="1D", tz="UTC")
    close = pd.Series([100.0, 110.0, 110.0], index=idx)
    pos = pd.Series([1.0, 0.0, 0.0], index=idx)
    fund = pd.Series([0.001], index=[idx[0] + pd.Timedelta("8h")])
    bt = pnl.backtest(close, pos, cost_rt=0.0008, funding=fund)
    assert bt["total"] == pytest.approx(0.10 - 0.0008 - 0.001)
    assert bt["n_trades"] == 1 and bt["avg_trade"] == pytest.approx(0.10 - 0.0008 - 0.001)
    short = pnl.backtest(close, -pos, cost_rt=0.0008, funding=fund)
    assert short["total"] == pytest.approx(-0.10 - 0.0008 + 0.001)


def test_hold_positions_expire():
    bars = pd.date_range("2024-01-01", periods=5, freq="1D", tz="UTC")
    d = pd.Series([1.0], index=bars[:1])
    assert pnl.hold_positions(d, bars, "2D").tolist() == [1, 1, 0, 0, 0]
    assert pnl.hold_positions(d, bars, None).tolist() == [1, 1, 1, 1, 1]


def test_regime_split_present():
    close, z, _ = _market()
    res = battery.continuous(z, close, ["1D"], expected_sign=1, n_perm=100, rule=np.sign)
    br = res["pnl"]["by_regime"]
    assert set(br) == {"BULL", "BEAR"} and br["BULL"]["bars"] + br["BEAR"]["bars"] == len(close) - 199


def _weekly(gap=True, seed=4):
    """Precio diario + señal semanal publicada los viernes 20:30 UTC, con un hueco de 6 semanas."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2019-01-01", periods=900, freq="1D", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(0.02 * rng.standard_normal(900))), index=idx)
    pub = pd.date_range("2019-01-04 20:30", "2021-06-01", freq="7D", tz="UTC")
    if gap:
        pub = pub[(pub < "2020-01-01") | (pub > "2020-02-15")]
    return close, pd.Series(1 + 0.1 * rng.random(len(pub)), index=pub)  # señal siempre "larga"


def test_n_effective_for_sparse_decisions():
    close, sig = _weekly(gap=False)
    sig = pd.Series(np.random.default_rng(1).standard_normal(len(sig)), index=sig.index)
    r = battery.continuous(sig, close, ["7D", "14D"], expected_sign=1, decision="on_update", n_perm=200)
    h7, h14 = r["horizons"]["7D"], r["horizons"]["14D"]
    assert h7["sparse_decisions"] and h7["n_effective"] == h7["n_overlap"]
    assert not h14["sparse_decisions"] and h14["n_effective"] == h14["n_nonoverlap"]
    # la p del auto-veredicto sigue siendo la no solapada
    assert verdict.auto_verdict(r)[2]["p"] == pytest.approx(h7["p_perm"])
    daily = battery.continuous(sig, close, ["7D"], expected_sign=1, n_perm=100)["horizons"]["7D"]
    assert not daily["sparse_decisions"] and daily["n_effective"] == daily["n_nonoverlap"]


def test_stale_guard_default_on_update():
    close, sig = _weekly()
    r = battery.continuous(sig, close, ["7D"], expected_sign=1, decision="on_update", n_perm=50, rule=np.sign)
    g = r["pnl"]["stale_guard"]
    assert g["applied"] and pd.Timedelta(g["max_age"]) == pd.Timedelta("10.5D")
    pos = r["_equity"].index  # grilla
    held = pnl.hold_positions(pd.Series(1.0, index=sig.index), pos, "10.5D")
    gap = held["2020-01-15":"2020-02-14"]
    assert (gap == 0).all()  # no arrastra la posición durante el hueco
    assert r["pnl"]["exposure"] < 0.97


def test_stale_guard_not_applied_when_explicit():
    close, sig = _weekly()
    r1 = battery.continuous(sig, close, ["7D"], expected_sign=1, decision="on_update", n_perm=50, rule=np.sign,
                            hold="30D")
    r2 = battery.continuous(sig, close, ["7D"], expected_sign=1, decision="on_update", n_perm=50, rule=np.sign,
                            max_age="60D")
    assert not r1["pnl"]["stale_guard"]["applied"] and r1["pnl"]["hold"] == "30D"
    assert not r2["pnl"]["stale_guard"]["applied"]
    assert r2["pnl"]["exposure"] > r1["pnl"]["exposure"] - 1e-9  # sin tope arrastra el hueco


def test_stale_guard_uses_signal_periodicity_not_bars():
    # señal diaria evaluada en barras de 1 h: el tope debe ser 36 h (1.5 × 1D), no 1.5 h.
    rng = np.random.default_rng(2)
    idx = pd.date_range("2022-01-01", periods=24 * 200, freq="1h", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(0.004 * rng.standard_normal(len(idx)))), index=idx)
    sig = pd.Series(rng.standard_normal(200), index=pd.date_range("2022-01-01", periods=200, freq="1D", tz="UTC"))
    r = battery.continuous(sig, close, ["1D"], expected_sign=1, n_perm=50, rule=np.sign)
    g = r["pnl"]["stale_guard"]
    assert pd.Timedelta(g["max_age"]) == pd.Timedelta("36h") and g["stale_decisions"] == 0
    assert r["pnl"]["exposure"] > 0.99


def test_stale_guard_note_in_verdict(tmp_path, monkeypatch):
    monkeypatch.setenv("OT_RESULTS_DIR", str(tmp_path))
    close, sig = _weekly()
    r = battery.continuous(sig, close, ["7D"], expected_sign=1, decision="on_update", n_perm=50, rule=np.sign)
    doc = verdict.write_result("K1-95", "guard", variants=[{"name": "a", "result": r, "primary": True}],
                               data_sources=[{"name": "s", "url": "file://x", "range": ""}], notes="base")
    assert "1.5 × periodicidad" in doc["notes"] and doc["n"]["observations_effective"] is not None


@pytest.mark.parametrize("decision", ["on_update", "each_bar"])
def test_stale_guard_floor_one_bar(decision):
    """(d) Señal cada 8 h sobre velas 1d: 1.5 × 8 h = 12 h < 1 barra -> el tope sube a 1 barra y la
    exposición queda igual que sin tope."""
    rng = np.random.default_rng(8)
    idx = pd.date_range("2021-01-01", periods=600, freq="1D", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(0.02 * rng.standard_normal(600))), index=idx)
    t8 = pd.date_range(pd.Timestamp("2020-12-31 16:00", tz="UTC"), idx[-1], freq="8h")
    sig = pd.Series(rng.standard_normal(len(t8)), index=t8)
    rule = lambda s: np.where(s > 0, 1.0, -1.0)  # noqa: E731
    r = battery.continuous(sig, close, ["1D"], expected_sign=1, decision=decision, n_perm=50, rule=rule)
    ref = battery.continuous(sig, close, ["1D"], expected_sign=1, decision=decision, n_perm=50, rule=rule,
                             hold="3650D")
    assert r["pnl"]["max_age_default"] == str(pd.Timedelta("1D"))
    assert r["pnl"]["stale_guard"]["periodicity"] == str(pd.Timedelta("8h"))
    assert r["pnl"]["exposure"] == pytest.approx(ref["pnl"]["exposure"])
    assert r["pnl"]["total"] == pytest.approx(ref["pnl"]["total"])
    assert ref["pnl"]["max_age_default"] is None


def test_stale_guard_floor_is_discriminating():
    """Publicaciones horarias de 01 a 22 UTC (mediana 1 h, p95 1 h -> sin piso el tope sería 1.5 h).
    En la vela de 00:00 el dato tiene 2 h: sin piso quedaría todo en 0; con piso de 1 barra no cambia."""
    rng = np.random.default_rng(9)
    idx = pd.date_range("2021-01-01", periods=300, freq="1D", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(0.02 * rng.standard_normal(300))), index=idx)
    days = pd.date_range(pd.Timestamp("2020-12-31", tz="UTC"), idx[-1], freq="1D")
    pub = pd.DatetimeIndex(sorted(d + pd.Timedelta(hours=h) for d in days for h in range(1, 23)))
    sig = pd.Series(rng.standard_normal(len(pub)), index=pub)
    rule = lambda s: np.where(s > 0, 1.0, -1.0)  # noqa: E731
    r = battery.continuous(sig, close, ["1D"], expected_sign=1, n_perm=50, rule=rule)
    g = r["pnl"]["stale_guard"]
    assert pd.Timedelta(g["periodicity"]) == pd.Timedelta("1h") and pd.Timedelta(g["p95_gap"]) == pd.Timedelta("1h")
    assert g["stale_decisions"] == 0 and pd.Timedelta(g["max_age"]) == pd.Timedelta("1D")
    assert r["pnl"]["max_age_default"] == str(pd.Timedelta("1D")) and r["pnl"]["exposure"] > 0.99
    no_floor = battery.continuous(sig, close, ["1D"], expected_sign=1, n_perm=50, rule=rule, max_age="1.5h")
    assert "pnl" not in no_floor or no_floor["pnl"]["exposure"] == 0  # un tope de 1.5 h vaciaría todo


def test_stale_guard_business_days_keeps_mondays():
    """Señal lun-vie a las 21:00 UTC sobre velas 1d (hallazgo de R): el fin de semana es parte de la
    periodicidad normal y no debe vaciar la posición de los lunes."""
    rng = np.random.default_rng(12)
    idx = pd.date_range("2021-01-01", periods=730, freq="1D", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(0.02 * rng.standard_normal(730))), index=idx)
    pub = pd.bdate_range("2020-12-28", "2022-12-30", tz="UTC") + pd.Timedelta("21h")
    sig = pd.Series(1 + 0.1 * rng.random(len(pub)), index=pub)
    r = battery.continuous(sig, close, ["1D"], expected_sign=1, n_perm=50, rule=np.sign)
    g = r["pnl"]["stale_guard"]
    assert pd.Timedelta(g["max_age"]) == pd.Timedelta("3.3D")
    assert g["stale_decisions"] == 0 and r["pnl"]["exposure"] >= 0.99


def _fake_continuous(ic0, p, phase_mean, k=72, sign=-1):
    h = {"ic_overlap": ic0 / 2, "hac_t_overlap": 1.0, "ic_nonoverlap": ic0, "p_perm": p, "n_nonoverlap": 300,
         "n_overlap": 20000, "oos": {"is_ic": ic0, "oos_ic": ic0}, "partial": {"ic": ic0, "p_perm": p},
         "ic_nonoverlap_offsets": {"mean": phase_mean, "min": -0.12, "max": 0.11, "k": k},
         "phase": {"mean": phase_mean, "min": -0.12, "max": 0.11, "n": k, "n_total": k}}
    h["phase_ok"] = bool(k <= 1 or (np.sign(phase_mean) == np.sign(ic0) and abs(phase_mean) >= 0.5 * abs(ic0)))
    return {"kind": "continuous", "primary": "3D", "expected_sign": sign, "horizons": {"3D": h},
            "pnl": {"total": 0.5, "sharpe": 0.8}}


def test_phase_lucky_ic_is_refuted():
    """Caso K1-17 ETH (auditoría R): fase 0 = -0.119 (p=0.015) pero media de 72 fases +0.005."""
    v, reasons, checks = verdict.auto_verdict(_fake_continuous(-0.119, 0.015, 0.005))
    assert v == verdict.REFUTED and "IC dependiente de fase" in reasons[0] and checks["phase_ok"] is False
    v2, _, c2 = verdict.auto_verdict(_fake_continuous(-0.119, 0.015, -0.09))
    assert v2 == verdict.EDGE and c2["phase_ok"] is True


def test_phase_ok_on_real_battery():
    close, z, _ = _market(n=24 * 400, b=0.0015, freq="1h", seed=21)
    res = battery.continuous(z, close, ["1D"], expected_sign=1, n_perm=300)
    h = res["horizons"]["1D"]
    assert h["ic_nonoverlap_offsets"]["k"] == 24 and h["phase_ok"] and h["phase_same_sign_share"] > 0.9
    noise = pd.Series(_ar1(len(close), 0.999, np.random.default_rng(5)), index=close.index)
    hn = battery.continuous(noise, close, ["1D"], expected_sign=1, n_perm=300)["horizons"]["1D"]
    assert hn["ic_nonoverlap_offsets"]["k"] == 24 and "phase_ok" in hn


def _hourly_null_panel(seed):
    rng = np.random.default_rng(seed)
    n = 24 * 600
    idx = pd.date_range("2022-01-01", periods=n, freq="1h", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(0.004 * rng.standard_normal(n))), index=idx)
    return close, pd.Series(rng.standard_normal(n), index=idx)  # IC verdadero = 0


def test_phase_lucky_end_to_end_not_edge():
    """Panel horario con IC verdadero 0 y horizonte 3D (72 fases). Semilla fija; dentro del test se
    comprueba que la fase 0 sale significativa y la media de fases es ~0; recién ahí, el veredicto."""
    close, sig = _hourly_null_panel(48)
    h0 = battery.continuous(sig, close, ["3D"], expected_sign=1, n_perm=1000)["horizons"]["3D"]
    sign = int(np.sign(h0["ic_nonoverlap"]))  # el "mecanismo" apunta al signo de la fase 0 (peor caso)
    res = battery.continuous(sig, close, ["3D"], expected_sign=sign, n_perm=1000, rule=np.sign)
    h = res["horizons"]["3D"]
    assert h["p_perm"] < 0.05 and abs(h["ic_nonoverlap"]) > 0.1
    assert h["phase"]["n"] == h["phase"]["n_total"] == 72
    assert abs(h["phase"]["mean"]) < 0.25 * abs(h["ic_nonoverlap"]) and h["phase_ok"] is False
    v, reasons, checks = verdict.auto_verdict(res)
    assert v not in (verdict.EDGE, verdict.WEAK) and "IC dependiente de fase" in reasons[0]
    line = verdict.md_line({"id": "K1-94", "title": "t", "verdict": v, "n_variants": 1,
                            "primary": verdict.summarize(res)})
    assert "fases μ=" in line and "k=72 ⚠" in line


def test_phase_ok_true_with_real_signal_and_edge():
    close, z, _ = _market(n=24 * 500, b=0.0015, freq="1h", seed=21)
    res = battery.continuous(z, close, ["1D"], expected_sign=1, n_perm=500, rule=np.sign)
    h = res["horizons"]["1D"]
    assert h["phase_ok"] and h["phase"]["n"] == 24 and h["phase"]["mean"] > 0.5 * h["ic_nonoverlap"]
    assert verdict.auto_verdict(res)[0] == verdict.EDGE


def test_phase_zero_tie_is_not_ok():
    rng = np.random.default_rng(3)
    idx = pd.date_range("2022-01-01", periods=24 * 60, freq="1h", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(0.004 * rng.standard_normal(len(idx)))), index=idx)
    const = pd.Series(1.0, index=idx)  # IC = NaN en todas las fases
    h = battery.continuous(const, close, ["1D"], expected_sign=1, n_perm=50)["horizons"]["1D"]
    assert h["phase"]["n"] > 1 and h["phase_ok"] is False
    # empates exactos en la regla
    from harness.stats import phase_consistent as pc
    assert pc(0.0, 0.0, 72) is False and pc(0.1, 0.0, 72) is False and pc(0.0, 0.1, 72) is False
    assert pc(np.nan, 0.1, 72) is False and pc(0.0, 0.0, 1) is True
    assert pc(-0.12, -0.07, 72) is True and pc(-0.12, -0.05, 72) is False and pc(-0.12, 0.05, 72) is False


def test_phase_check_only_for_continuous():
    rng = np.random.default_rng(11)
    n = 24 * 365 * 2
    idx = pd.date_range("2019-01-01", periods=n, freq="1h", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(0.005 * rng.standard_normal(n))), index=idx)
    ev = pd.date_range("2019-02-06 19:00", periods=40, freq="17D", tz="UTC")
    r = battery.event(close, ev, "-24h", "0h", expected_sign=1, n_placebo=300)
    s = verdict.summarize(r)
    assert "phase_ok" not in s and verdict.auto_verdict(r)[2].get("phase_ok", True) is True


def test_event_duplicate_anchors_are_deduplicated(tmp_path, monkeypatch):
    """Mismo instante anunciado en 2-3 artículos cuenta una sola vez (auditoría R de K2-03)."""
    rng = np.random.default_rng(13)
    n = 24 * 365 * 2
    idx = pd.date_range("2020-01-01", periods=n, freq="1h", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(0.005 * rng.standard_normal(n))), index=idx)
    ev = pd.date_range("2020-02-03 14:00", periods=30, freq="19D", tz="UTC")
    dup = ev.append(ev[:10]).append(ev[:4])  # 10 dobles y 4 triples, desordenados
    base = battery.event(close, ev, "0h", "24h", expected_sign=1, n_placebo=500, seed=3)
    r = battery.event(close, dup[::-1], "0h", "24h", expected_sign=1, n_placebo=500, seed=3)
    assert (r["n_raw"], r["n_unique"], r["n_events"], r["n_duplicates_dropped"]) == (44, 30, 30, 14)
    for k in ("mean", "placebo_mean", "p_placebo", "hit_rate"):
        assert r[k] == pytest.approx(base[k])
    assert r["vol_normalized"]["p_placebo"] == pytest.approx(base["vol_normalized"]["p_placebo"])
    assert r["pnl"]["n_trades"] == base["pnl"]["n_trades"] == 30
    assert r["pnl"]["total"] == pytest.approx(base["pnl"]["total"])
    assert base["n_raw"] == base["n_unique"] == 30
    monkeypatch.setenv("OT_RESULTS_DIR", str(tmp_path))
    doc = verdict.write_result("K2-99", "dup", variants=[{"name": "a", "result": r, "primary": True}],
                               data_sources=[{"name": "s", "url": "file://x", "range": ""}], notes="base")
    assert doc["n"]["events_raw"] == 44 and doc["n"]["events_unique"] == 30
    assert "14 por mismo instante" in doc["notes"] and "misma vela" not in doc["notes"]
    assert doc["n"]["events_dup_instant"] == 14 and doc["n"]["events_dup_bar"] == 0
    doc0 = verdict.write_result("K2-98", "nodup", variants=[{"name": "a", "result": base, "primary": True}],
                                data_sources=[{"name": "s", "url": "file://x", "range": ""}], notes="base")
    assert doc0["notes"] == "base"


def test_event_anchors_in_same_bar_count_once(tmp_path, monkeypatch):
    """Dos anclas a minutos de distancia dentro de la misma vela 1h usan las mismas velas de ventana:
    cuentan como una (se conserva la más temprana), distinguido de 'mismo instante'."""
    rng = np.random.default_rng(14)
    n = 24 * 365 * 2
    idx = pd.date_range("2020-01-01", periods=n, freq="1h", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(0.005 * rng.standard_normal(n))), index=idx)
    ev = pd.date_range("2020-02-03 14:05", periods=30, freq="19D", tz="UTC")
    near = ev[:8] + pd.Timedelta("40min")  # misma vela (14:00-15:00) que su par
    exact = ev[:3]  # mismo instante
    other = ev[:2] + pd.Timedelta("2h")  # vela distinta: NO es duplicado
    base = battery.event(close, ev.append(other), "0h", "24h", expected_sign=1, n_placebo=500, seed=4)
    r = battery.event(close, ev.append(near).append(exact).append(other), "0h", "24h", expected_sign=1,
                      n_placebo=500, seed=4)
    assert (r["n_raw"], r["n_dup_instant"], r["n_dup_bar"], r["n_unique"], r["n_events"]) == (43, 3, 8, 32, 32)
    for k in ("mean", "placebo_mean", "p_placebo", "hit_rate"):
        assert r[k] == pytest.approx(base[k])
    assert r["pnl"]["total"] == pytest.approx(base["pnl"]["total"])
    assert [e["anchor"] for e in r["events"]] == [e["anchor"] for e in base["events"]]  # conserva la más temprana
    monkeypatch.setenv("OT_RESULTS_DIR", str(tmp_path))
    doc = verdict.write_result("K2-97", "bar", variants=[{"name": "a", "result": r, "primary": True}],
                               data_sources=[{"name": "s", "url": "file://x", "range": ""}])
    assert "3 por mismo instante y 8 por misma vela" in doc["notes"]
    assert (doc["n"]["events_raw"], doc["n"]["events_unique"]) == (43, 32)


def test_event_anchors_close_but_different_bars_not_merged():
    """13:55 y 14:05 con velas 1h (fin de vela a las 14:00): 10 min de distancia pero velas distintas,
    ventanas distintas -> NO se fusionan (criterio 2 de R)."""
    rng = np.random.default_rng(15)
    n = 24 * 365 * 2
    idx = pd.date_range("2020-01-01", periods=n, freq="1h", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(0.005 * rng.standard_normal(n))), index=idx)
    a = pd.date_range("2020-02-03 13:55", periods=25, freq="23D", tz="UTC")
    b = a + pd.Timedelta("10min")  # 14:05
    r = battery.event(close, a.append(b), "0h", "24h", expected_sign=1, n_placebo=200, seed=5)
    assert (r["n_raw"], r["n_dup_instant"], r["n_dup_bar"], r["n_unique"]) == (50, 0, 0, 50)
    ra = battery.event(close, a, "0h", "24h", expected_sign=1, n_placebo=200, seed=5)
    rb = battery.event(close, b, "0h", "24h", expected_sign=1, n_placebo=200, seed=5)
    assert ra["mean"] != pytest.approx(rb["mean"])  # ventanas realmente distintas


def test_pnl_period_starts_with_signal_no_sharpe_dilution():
    """Señal que arranca a mitad de la historia de precios (hallazgo R en K4-17): Sharpe y retorno
    anual se miden sobre el tramo con señal; total, maxDD y trades no cambian."""
    close, z, _ = _market(n=2000, seed=31)
    late = z.iloc[1000:]
    r = battery.continuous(late, close, ["1D"], expected_sign=1, n_perm=100, rule=np.sign)
    p = r["pnl"]
    assert p["period"][0] == str(late.index[0]) and p["bars"] == 1000
    full_pos = pnl.hold_positions(pd.Series(np.sign(late.to_numpy()), index=late.index), close.index, None)
    diluted = pnl.backtest(close, full_pos)  # comportamiento anterior: toda la serie de precios
    trimmed = pnl.backtest(close.iloc[1000:], full_pos.iloc[1000:])
    assert p["total"] == pytest.approx(diluted["total"]) and p["n_trades"] == diluted["n_trades"]
    assert p["max_dd"] == pytest.approx(diluted["max_dd"])
    assert p["sharpe"] == pytest.approx(trimmed["sharpe"])
    assert p["sharpe"] == pytest.approx(diluted["sharpe"] / np.sqrt(0.5), rel=0.02)
    assert p["ann_return"] == pytest.approx(diluted["ann_return"] / 0.5, rel=0.01)


def test_event_pnl_period_is_event_span():
    rng = np.random.default_rng(16)
    n = 24 * 365 * 3
    idx = pd.date_range("2019-01-01", periods=n, freq="1h", tz="UTC")
    close = pd.Series(100 * np.exp(np.cumsum(0.005 * rng.standard_normal(n))), index=idx)
    ev = pd.date_range("2020-06-03 14:00", periods=30, freq="13D", tz="UTC")
    r = battery.event(close, ev, "-24h", "0h", expected_sign=1, n_placebo=200)
    assert r["pnl"]["period"][0] == str(ev[0] - pd.Timedelta("24h"))
    assert pd.Timestamp(r["pnl"]["period"][1]) == ev[-1] + pd.Timedelta("1h")
    assert r["pnl"]["n_trades"] == 30


def test_pnl_window_low_exposure_full_coverage_unchanged():
    """(b) Señal que existe en toda la serie pero opera poco: la ventana es toda la serie, los días flat
    siguen contando como P&L 0 y el Sharpe es idéntico al de la versión sin recorte."""
    close, z, _ = _market(n=1500, seed=33)
    rule = lambda s: np.where(s > 2.0, 1.0, 0.0)  # noqa: E731  exposición baja
    r = battery.continuous(z, close, ["1D"], expected_sign=1, n_perm=100, rule=rule)
    p = r["pnl"]
    assert p["exposure"] < 0.1 and p["coverage"] == pytest.approx(1.0)
    assert p["window_start"] == str(close.index[0]) and p["window_end"] == str(close.index[-1])
    full_pos = pnl.hold_positions(pd.Series(rule(z), index=z.index, dtype=float), close.index, None)
    old = pnl.backtest(close, full_pos)
    assert p["sharpe"] == pytest.approx(old["sharpe"]) and p["ann_return"] == pytest.approx(old["ann_return"])
    assert p["bars"] == old["bars"]


def test_pnl_window_coverage_half():
    close, z, _ = _market(n=2000, seed=31)
    p = battery.continuous(z.iloc[1000:], close, ["1D"], expected_sign=1, n_perm=50, rule=np.sign)["pnl"]
    assert p["coverage"] == pytest.approx(0.5) and p["window_start"] == str(close.index[1000])


def test_data_end_cut_continuous_and_event(tmp_path, monkeypatch):
    """OT_DATA_END recorta precio, señal, controles y funding; resultado idéntico a recortar a mano.
    Sin la variable no cambia nada. El JSON registra data_end."""
    import harness
    close, z, _ = _market(n=1200, seed=41)
    fund = pd.Series(0.0001, index=pd.date_range(close.index[0], close.index[-1], freq="8h"))
    ctrl = {"c1": z.rolling(5).mean()}
    end = close.index[800]
    kw = dict(expected_sign=1, n_perm=200, rule=np.sign)
    monkeypatch.delenv("OT_DATA_END", raising=False)
    assert harness.data_end() is None and harness.cut_to_data_end(z) is z
    full = battery.continuous(z, close, ["1D"], controls=ctrl, funding=fund, **kw)
    manual = battery.continuous(z[z.index <= end], close[close.index <= end], ["1D"],
                                controls={"c1": ctrl["c1"][ctrl["c1"].index <= end]},
                                funding=fund[fund.index <= end], **kw)
    monkeypatch.setenv("OT_DATA_END", end.strftime("%Y-%m-%dT%H:%MZ"))
    assert harness.data_end() == end
    cut = battery.continuous(z, close, ["1D"], controls=ctrl, funding=fund, **kw)
    assert cut["data_end"] == str(end) and full["data_end"] is None
    for k in ("ic_nonoverlap", "p_perm", "n_overlap"):
        assert cut["horizons"]["1D"][k] == pytest.approx(manual["horizons"]["1D"][k])
    assert cut["pnl"]["total"] == pytest.approx(manual["pnl"]["total"])
    assert cut["pnl"]["sharpe"] == pytest.approx(manual["pnl"]["sharpe"])
    assert pd.Timestamp(cut["range"][1]) <= end < pd.Timestamp(full["range"][1])
    # eventos: los que no tienen la ventana completa antes del corte se descartan
    rng = np.random.default_rng(17)
    n = 24 * 365 * 2
    idx = pd.date_range("2020-01-01", periods=n, freq="1h", tz="UTC")
    px = pd.Series(100 * np.exp(np.cumsum(0.005 * rng.standard_normal(n))), index=idx)
    ev = pd.date_range("2020-02-03 14:00", periods=40, freq="17D", tz="UTC")
    eend = ev[29] + pd.Timedelta("1h")
    monkeypatch.setenv("OT_DATA_END", eend.isoformat())
    re = battery.event(px, ev, "-24h", "0h", expected_sign=1, n_placebo=200)
    monkeypatch.delenv("OT_DATA_END")
    rm = battery.event(px[px.index <= eend], ev[:30], "-24h", "0h", expected_sign=1, n_placebo=200)
    assert re["n_events"] == rm["n_events"] == 30 and re["data_end"] == str(eend)
    assert re["mean"] == pytest.approx(rm["mean"]) and re["p_placebo"] == pytest.approx(rm["p_placebo"])
    monkeypatch.setenv("OT_RESULTS_DIR", str(tmp_path))
    doc = verdict.write_result("K1-93", "cut", variants=[{"name": "a", "result": cut, "primary": True}],
                               data_sources=[{"name": "s", "url": "file://x", "range": ""}])
    assert doc["data_end"] == str(end)


def test_data_end_two_runs_bit_identical(monkeypatch):
    """Punto 4 de R: dos corridas con el mismo OT_DATA_END dan resultados idénticos bit a bit,
    aunque la serie de entrada siga creciendo después del corte."""
    close, z, _ = _market(n=1200, seed=42)
    fund = pd.Series(0.0001, index=pd.date_range(close.index[0], close.index[-1], freq="8h"))
    monkeypatch.setenv("OT_DATA_END", close.index[900].isoformat())
    kw = dict(expected_sign=1, n_perm=300, rule=np.sign, funding=fund)
    a = verdict.clean(battery.continuous(z.iloc[:1000], close.iloc[:1000], ["1D", "3D"], **kw), ndigits=17)
    b = verdict.clean(battery.continuous(z, close, ["1D", "3D"], **kw), ndigits=17)  # más datos después del corte
    assert a == b
    rng = np.random.default_rng(18)
    idx = pd.date_range("2020-01-01", periods=24 * 500, freq="1h", tz="UTC")
    px = pd.Series(100 * np.exp(np.cumsum(0.005 * rng.standard_normal(len(idx)))), index=idx)
    ev = pd.date_range("2020-02-03 14:00", periods=30, freq="15D", tz="UTC")
    monkeypatch.setenv("OT_DATA_END", ev[20].isoformat())
    e1 = verdict.clean(battery.event(px.iloc[: 24 * 400], ev[:25], "-24h", "0h", expected_sign=1, n_placebo=300),
                       ndigits=17)
    e2 = verdict.clean(battery.event(px, ev, "-24h", "0h", expected_sign=1, n_placebo=300), ndigits=17)
    assert e1 == e2


def _hourly(seed, days=200):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2021-01-01", periods=24 * days, freq="1h", tz="UTC")
    return pd.Series(100 * np.exp(np.cumsum(0.004 * rng.standard_normal(len(idx)))), index=idx)


def test_event_placebo_all_strata_empty(tmp_path, monkeypatch):
    """Eventos diarios a las 14:00 con ventana 0-4h y placebo por hora: todo candidato de las 14:00
    choca con un evento -> no hay placebo válido. p_placebo=None + nota (bug K2-18, auditoría R)."""
    c = _hourly(1)
    ev = pd.date_range("2021-01-01 14:00", periods=200, freq="1D", tz="UTC")
    r = battery.event(c, ev, "0h", "4h", expected_sign=1, match=("hour",), n_placebo=500)
    assert r["p_placebo"] is None and r["placebo_mean"] is None and r["p_one_sided"] is None
    assert r["note"] == "[harness] placebo vacío: estratos sin candidatos"
    assert r["n_tested"] == 0 and r["n_without_placebo"] == r["n_events"] == 200
    assert r["mean"] is not None  # la CAR observada se sigue reportando
    v, reasons, _ = verdict.auto_verdict(r)
    assert v == verdict.REFUTED and reasons[0].startswith("NO-EVALUABLE:") and "placebo vacío" in reasons[0]
    monkeypatch.setenv("OT_RESULTS_DIR", str(tmp_path))
    doc = verdict.write_result("K2-96", "empty", variants=[{"name": "a", "result": r, "primary": True}],
                               data_sources=[{"name": "s", "url": "file://x", "range": ""}], notes="base")
    assert doc["primary"]["p_placebo"] is None and "placebo vacío" in doc["notes"]
    assert doc["n"]["events_without_placebo"] == 200
    assert "⚠ NO-EVALUABLE" in (tmp_path / "K2.md").read_text()


def test_event_placebo_partially_empty_strata_excluded_from_p():
    """Mezcla: 14:00 diario (estrato vacío) + 03:00 cada 9 días (estrato con candidatos). Los de las
    14:00 se reportan sin placebo y no entran en el p; no se emparejan contra otra hora."""
    c = _hourly(2)
    ev14 = pd.date_range("2021-01-01 14:00", periods=200, freq="1D", tz="UTC")
    ev03 = pd.date_range("2021-01-08 03:00", periods=20, freq="9D", tz="UTC")
    r = battery.event(c, ev14.append(ev03), "0h", "4h", expected_sign=1, match=("hour",), n_placebo=500)
    assert r["n_events"] == 220 and r["n_tested"] == 20 and r["n_without_placebo"] == 200
    assert r["n_events_no_placebo"] == 200
    assert r["strata_without_candidates"] == ["14"] and "200 eventos sin placebo" in r["note"]
    car03 = [e["ret"] for e in r["events"] if pd.Timestamp(e["anchor"]).hour == 3]
    assert r["mean_tested"] == pytest.approx(np.mean(car03))
    assert r["p_placebo"] is not None and 0 < r["p_placebo"] <= 1
    assert r["mean"] == pytest.approx(np.mean([e["ret"] for e in r["events"]]))
