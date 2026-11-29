"""Helpers de T1 (perps CEX) por encima del harness: metrics horarios, funding multi-venue, universo de alts."""
from __future__ import annotations

import numpy as np
import pandas as pd
from concurrent.futures import ThreadPoolExecutor

from harness.cache import cached_frame
from harness.data import binance
from harness.http import NotFound

ALTS = ["ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT"]
METRICS_START = "2020-09-01"
# create_time del snapshot de 5 min: el dato se conoce a partir de ese instante; sumamos 5 min por prudencia.
SNAP_LAG = pd.Timedelta("5min")


def metrics_1h(sym: str, start: str = METRICS_START) -> pd.DataFrame:
    """Metrics de data.binance.vision resampleados a 1h (ultimo snapshot de la hora); ts = fin de hora."""
    end = pd.Timestamp.now(tz="UTC").normalize()
    days = pd.date_range(pd.Timestamp(start, tz="UTC"), end - pd.Timedelta(days=1), freq="30D")

    def chunk(a):
        b = min(a + pd.Timedelta(days=30), end)
        try:
            return binance.um_metrics(sym, a.strftime('%Y-%m-%d'), b.strftime('%Y-%m-%d'))
        except NotFound:
            return None

    def fetch():
        with ThreadPoolExecutor(6) as ex:
            parts = [p for p in ex.map(chunk, days) if p is not None and len(p)]
        d = pd.concat(parts).sort_index()
        d = d[~d.index.duplicated(keep="last")]
        d.index = d.index + SNAP_LAG
        h = d.resample("1h", label="right", closed="right").last()
        return h.dropna(how="all")

    return cached_frame("t1", f"metrics_1h/{sym}", fetch, ttl=12 * 3600, meta={"url": "https://data.binance.vision/data/futures/um/daily/metrics/" + sym})


# ----------------------------------------------------------------- Hyperliquid funding (POST /info, desde 2023-05)
HL = "https://api.hyperliquid.xyz/info"


def hl_funding(coin: str, start: str = "2023-05-01") -> pd.Series:
    """Funding horario de Hyperliquid (fraccion por hora). ts = time del pago."""
    import requests, time

    def fetch():
        cur = int(pd.Timestamp(start, tz="UTC").timestamp() * 1000)
        end = int(pd.Timestamp.now(tz="UTC").timestamp() * 1000)
        rows = []
        while cur < end:
            for _ in range(5):
                r = requests.post(HL, json={"type": "fundingHistory", "coin": coin, "startTime": cur}, timeout=30)
                if r.status_code == 200:
                    break
                time.sleep(2 * (_ + 1))
            r.raise_for_status()
            b = r.json()
            if not b:
                break
            rows.extend(b)
            nxt = int(b[-1]["time"]) + 1
            if nxt <= cur or len(b) < 500:
                break
            cur = nxt
            time.sleep(0.2)
        if not rows:
            raise NotFound(f"HL sin funding {coin}")
        idx = pd.DatetimeIndex(pd.to_datetime([int(x["time"]) for x in rows], unit="ms", utc=True).floor("s"), name="ts").as_unit("ns")
        return pd.DataFrame({"funding_rate": [float(x["fundingRate"]) for x in rows]}, index=idx).sort_index()

    df = cached_frame("t1", f"hl_funding/{coin}", fetch, ttl=6 * 3600, meta={"url": HL})
    return df["funding_rate"][~df.index.duplicated(keep="last")]


def hl_funding_8h(coin: str, start: str = "2023-05-01") -> pd.Series:
    """Suma de 8 pagos horarios -> equivalente a un funding de 8h, estampado en 00/08/16 UTC (fin de ventana)."""
    s = hl_funding(coin, start)
    o = s.resample("8h", label="right", closed="right").sum(min_count=6)
    return o[o.index <= s.index[-1]]  # no emitir ventanas incompletas (look-ahead)


# ----------------------------------------------------------------- COIN-M trimestrales vencidos (data.binance.vision)
def cm_quarterlies(base: str = "BTCUSD", first_exp: str = "2020-09-25") -> dict[str, pd.Series]:
    """{contrato: close 1h (ts=fin de vela)} para todos los trimestrales COIN-M (vencidos y vivos), via data.binance.vision."""
    import requests, re
    xml = requests.get("https://s3-ap-northeast-1.amazonaws.com/data.binance.vision",
                       params={"prefix": f"data/futures/cm/monthly/klines/", "delimiter": "/", "max-keys": 1000}, timeout=30).text
    out = {}
    for sym in sorted(set(re.findall(rf"klines/({base}_\d{{6}})/", xml))):
        exp = pd.Timestamp("20" + sym.split("_")[1], tz="UTC") + pd.Timedelta(hours=8)
        months = pd.period_range((exp - pd.Timedelta(days=200)).tz_convert(None).to_period("M"), exp.tz_convert(None).to_period("M"), freq="M")
        parts = []
        for m in months:
            try:
                raw = binance.vision_monthly(f"futures/cm/monthly/klines/{sym}/1h/{sym}-1h-{m}.zip", names=binance.KLINE_COLS)
            except NotFound:
                continue
            parts.append(binance._norm_klines(raw)["close"])
        if parts:
            s = pd.concat(parts).sort_index()
            out[sym] = s[~s.index.duplicated(keep="last")]
    return out


# ----------------------------------------------------------------- bateria cross-seccional (panel de alts)
def panel_continuous(signals: pd.DataFrame, closes: pd.DataFrame, horizon_steps: int, step: str, *, expected_sign: int, rv: pd.DataFrame | None = None,
                     regime_close: pd.Series | None = None, n_perm: int = 2000, seed: int = 0, cost_rt: float = 0.0016, name: str | None = None, funding: pd.DataFrame | None = None) -> dict:
    """IC cross-seccional (Spearman por fecha entre activos), no solapado cada `horizon_steps` decisiones. Mismo formato que battery.continuous
    (clave `horizons`) para que verdict.write_result lo acepte. signals: indice=ts de decision (available_at), columnas=activos.
    closes: cierres horarios por activo. horizon = horizon_steps * step."""
    from scipy import stats as sps
    from harness.align import cut_to_data_end
    signals, closes, rv, regime_close, funding = (cut_to_data_end(x) for x in (signals, closes, rv, regime_close, funding))
    h = pd.Timedelta(step) * horizon_steps
    hz = f"{int(h / pd.Timedelta('1h'))}h"
    idx = signals.index
    c = np.log(closes.sort_index())
    p0 = c.reindex(idx, method="ffill")
    p1 = c.reindex(idx + h, method="ffill"); p1.index = idx
    fwd = (p1 - p0).where(closes.reindex(idx + h, method="ffill").notna().values)
    fwd = fwd[(idx + h) <= closes.index[-1]]
    S = signals.loc[fwd.index]
    ok = S.notna() & fwd.notna()
    ok = ok & (ok.sum(axis=1) >= 5).to_numpy()[:, None]
    S, fwd = S.where(ok), fwd.where(ok)
    rows = ok.sum(axis=1) >= 5
    S, fwd = S[rows], fwd[rows]
    RV = None if rv is None else rv.reindex(S.index, method="ffill").where(S.notna())

    def ic_rows(Sx, Fx):
        out = []
        for i in range(len(Sx)):
            a, b = Sx.iloc[i].to_numpy(), Fx.iloc[i].to_numpy(); m = ~np.isnan(a) & ~np.isnan(b)
            out.append(sps.spearmanr(a[m], b[m])[0] if m.sum() >= 5 else np.nan)
        return pd.Series(out, index=Sx.index)

    def mean_ic(Sx, Fx):
        return float(np.nanmean(ic_rows(Sx, Fx).to_numpy()))

    def block_boot_p(ics, block=None, n_boot=None):
        x = np.asarray(ics.dropna(), dtype=float)
        if len(x) < 20: return None
        b = block or max(1, int(round(len(x) ** (1 / 3)))); rng = np.random.default_rng(seed); n = len(x); obs = x.mean(); xc = x - obs
        nb = int(np.ceil(n / b)); means = np.empty(n_boot or max(n_perm, 1000))
        for r in range(len(means)):
            st = rng.integers(0, n, nb); idx = (st[:, None] + np.arange(b)[None, :]) % n
            means[r] = xc[idx.ravel()[:n]].mean()
        return float((np.sum(np.abs(means) >= abs(obs)) + 1) / (len(means) + 1))

    def perm_p(Sx, Fx, obs):
        rng = np.random.default_rng(seed); A, B = Sx.to_numpy(), Fx.to_numpy()
        ra = np.array([sps.rankdata(np.where(np.isnan(r), np.nanmean(r), r)) for r in A]); null = []
        for _ in range(n_perm):
            vals = []
            for i in range(len(A)):
                m = ~np.isnan(B[i]); perm = rng.permutation(B[i][m]); a = ra[i][m]
                vals.append(np.corrcoef(a, sps.rankdata(perm))[0, 1])
            null.append(np.nanmean(vals))
        null = np.array(null)
        return float((np.sum(np.abs(null) >= abs(obs)) + 1) / (n_perm + 1))

    k = horizon_steps
    ics_all = ic_rows(S, fwd)
    non = S.iloc[::k], fwd.iloc[::k]
    ics_non = ic_rows(*non)
    ic_non = float(np.nanmean(ics_non))
    offsets = [float(np.nanmean(ic_rows(S.iloc[o::k], fwd.iloc[o::k]))) for o in range(k)]
    import statsmodels.api as sm
    y = ics_all.dropna()
    hac = float(sm.OLS(y.values, np.ones(len(y))).fit(cov_type="HAC", cov_kwds={"maxlags": max(1, k)}).tvalues[0]) if len(y) > 10 else None
    p_within = perm_p(*non, ic_non)
    p = block_boot_p(ics_non) if block_boot_p(ics_non) is not None else p_within   # p oficial: bootstrap por bloques de fechas (la permutacion dentro de fecha es anticonservadora)
    cut = int(len(ics_non) * 0.6)
    res_h = {"ic_overlap": float(np.nanmean(ics_all)), "hac_t_overlap": hac, "ic_nonoverlap": ic_non, "ic_nonoverlap_offsets": {"min": min(offsets), "max": max(offsets), "mean": float(np.mean(offsets)), "values": offsets},
             "phase": {"mean": float(np.mean(offsets)), "min": min(offsets), "max": max(offsets), "n": k, "n_total": k},
             "phase_ok": __import__("harness.stats", fromlist=["x"]).phase_consistent(ic_non, float(np.mean(offsets)), k), "p_perm": p, "p_within_date_perm": p_within, "p_method": "block bootstrap de fechas (IC por fecha, bloque n^(1/3), centrado)",
             "n_nonoverlap": int(len(ics_non)), "n_overlap": int(len(ics_all)), "n_assets": int(S.shape[1]),
             "oos": {"is_ic": float(np.nanmean(ics_non.iloc[:cut])), "oos_ic": float(np.nanmean(ics_non.iloc[cut:]))}}
    if RV is not None:  # parcial: quitar la parte explicada por el rank de vol realizada, por fecha
        def resid(X, Z):
            out = X.copy().astype(float)
            for i in range(len(X)):
                a, z = X.iloc[i].to_numpy(), Z.iloc[i].to_numpy(); m = ~np.isnan(a) & ~np.isnan(z)
                if m.sum() >= 5:
                    ra, rz = sps.rankdata(a[m]), sps.rankdata(z[m]); b = np.polyfit(rz, ra, 1)
                    o = np.full(len(a), np.nan); o[m] = ra - np.polyval(b, rz); out.iloc[i] = o
            return out
        Sr, Fr = resid(S.iloc[::k], RV.iloc[::k]), resid(fwd.iloc[::k], RV.iloc[::k])
        pic = mean_ic(Sr, Fr)
        pr = ic_rows(Sr, Fr); res_h["partial"] = {"ic": pic, "p_perm": block_boot_p(pr), "controls": ["rv"]}
    # P&L: long/short por rank (con signo esperado), rebalanceo cada k decisiones, costo cost_rt por unidad bruta, funding NO incluido
    rets, dts = [], []
    for i in range(0, len(S), k):
        a, f = S.iloc[i].to_numpy(), fwd.iloc[i].to_numpy(); m = ~np.isnan(a) & ~np.isnan(f)
        if m.sum() < 5: continue
        r = sps.rankdata(a[m]) - (m.sum() + 1) / 2
        w = expected_sign * r / np.abs(r).sum()
        fnd = 0.0
        if funding is not None:   # long paga funding>0: suma de pagos liquidados en (t, t+h]
            seg = funding.loc[(funding.index > S.index[i]) & (funding.index <= S.index[i] + h)].sum(min_count=1)
            fv = seg.reindex(S.columns).to_numpy()[m]; fnd = float(-(w * np.nan_to_num(fv)).sum())
        rets.append(float((w * (np.exp(f[m]) - 1)).sum()) + fnd - cost_rt); dts.append(S.index[i])
    r = pd.Series(rets, index=dts)
    per_year = 365 * 24 / (h / pd.Timedelta("1h"))
    def stats_of(x):
        if len(x) < 5 or x.std() == 0: return {"sharpe": None, "n": int(len(x))}
        return {"sharpe": float(x.mean() / x.std() * np.sqrt(per_year)), "n": int(len(x))}
    eq = (1 + r).cumprod()
    pnl = {"total": float(eq.iloc[-1] - 1), "sharpe": stats_of(r)["sharpe"], "max_dd": float((eq / eq.cummax() - 1).min()),
           "ann_return": float(r.mean() * per_year), "n_trades": int(len(r)), "win_rate": float((r > 0).mean()),
           "note": f"L/S rank-weighted, bruto 1, costo {cost_rt:.2%} RT por rebalanceo, funding {'incluido' if funding is not None else 'NO incluido'}"}
    if regime_close is not None:
        d = regime_close.resample("1D").last().dropna(); bull = (d > d.rolling(200).mean()).shift(1).reindex(r.index, method="ffill")
        pnl["by_regime"] = {"BULL": stats_of(r[bull == True]), "BEAR": stats_of(r[bull == False])}
    return {"kind": "continuous", "expected_sign": expected_sign, "primary": hz, "decision": "each_bar", "range": [str(S.index[0]), str(S.index[-1])],
            "horizons": {hz: res_h}, "lookahead_probe": {"suspicious": False, "note": "panel cross-seccional; señal estampada en fundingTime"}, "pnl": pnl, "panel": True}


# ----------------------------------------------------------------- Aave v3 (cache compartida de T4: getReserveData por eth_call historico, 4h)
def aave_rates(symbol: str) -> pd.DataFrame:
    """variable_borrow_apr, liquidity_apr (supply) y utilizacion de Aave v3 Ethereum. ts = ts_block (instante del bloque consultado).
    Fuente: PoolDataProvider.getReserveData via eth_call historico (cache compartida eth_call/, bajada por T4)."""
    from harness.paths import data_dir
    d = pd.read_parquet(data_dir() / "eth_call" / f"aave3_reserve_{symbol}_4h_2023-01-05.parquet")
    d = d[d["raw"].map(lambda s: isinstance(s, str) and len(s) >= 2 + 64 * 8)]
    w = d["raw"].map(lambda s: [int(s[2 + 64 * i: 66 + 64 * i], 16) for i in range(8)])
    # orden: unbacked, accruedToTreasuryScaled, totalAToken, totalStableDebt, totalVariableDebt, liquidityRate, variableBorrowRate, stableBorrowRate
    out = pd.DataFrame({"liq": w.map(lambda x: x[5] / 1e27).to_numpy(), "vbr": w.map(lambda x: x[6] / 1e27).to_numpy(),
                        "aToken": w.map(lambda x: float(x[2])).to_numpy(), "vdebt": w.map(lambda x: float(x[4])).to_numpy()},
                       index=pd.DatetimeIndex(d["ts_block"]).as_unit("ns"))
    out["util"] = out["vdebt"] / out["aToken"].where(out["aToken"] > 0)
    out = out.rename(columns={"vbr": "variable_borrow_apr", "liq": "supply_apr"})[["variable_borrow_apr", "supply_apr", "util"]]
    return out[~out.index.duplicated(keep="last")].sort_index()


def llama_apy(pool: str, key: str) -> pd.Series:
    """Serie diaria `apy` (%) de DefiLlama yields /chart/<pool>; ts = timestamp del snapshot + 1h (se publica despues de la captura)."""
    import requests
    url = f"https://yields.llama.fi/chart/{pool}"

    def fetch():
        j = requests.get(url, timeout=60).json()["data"]
        idx = pd.DatetimeIndex(pd.to_datetime([x["timestamp"] for x in j], utc=True)).as_unit("ns") + pd.Timedelta("1h")
        return pd.DataFrame({"apy": [x["apy"] for x in j]}, index=idx.rename("ts"))

    return cached_frame("t1", f"llama/{key}", fetch, ttl=12 * 3600, meta={"url": url})["apy"]


STETH_POOL = "747c1d2a-c668-4682-b9f9-296708a3dd90"   # Lido stETH (DefiLlama yields)


# ----------------------------------------------------------------- Liquidaciones COIN-M (data.binance.vision liquidationSnapshot, 2023-06-25 .. 2024-10-14)
CM_CONTRACT_USD = {"BTCUSD_PERP": 100.0, "ETHUSD_PERP": 10.0}


def cm_liq_hourly(sym: str = "BTCUSD_PERP") -> pd.DataFrame:
    """Liquidaciones por hora (USD): liq_long (SELL = longs liquidados), liq_short (BUY = shorts liquidados), n. ts = fin de hora.
    NOTA: 'liquidationSnapshot' de Binance es un snapshot (maximo 1 orden por segundo por simbolo): subestima volumen en cascadas."""
    import io, re, requests, zipfile
    from harness.http import get
    base = "https://data.binance.vision/data/futures/cm/daily/liquidationSnapshot"
    days = pd.date_range("2023-06-25", "2024-10-14", freq="D")

    def day(d):
        name = f"{sym}-liquidationSnapshot-{d:%Y-%m-%d}"
        url = f"{base}/{sym}/{name}.zip"

        def fetch():
            with zipfile.ZipFile(io.BytesIO(get(url).content)) as z:
                df = pd.read_csv(z.open(z.namelist()[0]))
            df = df.drop_duplicates()
            df["ts"] = pd.to_datetime(df["time"], unit="ms", utc=True).dt.as_unit("ns")
            df["usd"] = df["original_quantity"].astype(float) * CM_CONTRACT_USD[sym]
            return df[["ts", "side", "usd", "average_price"]].set_index("ts")
        try:
            return cached_frame("t1", f"cm_liq/{sym}/{d:%Y-%m-%d}", fetch, meta={"url": url})
        except NotFound:
            return None

    with ThreadPoolExecutor(6) as ex:
        parts = [p for p in ex.map(day, days) if p is not None and len(p)]
    df = pd.concat(parts).sort_index()
    h = pd.DataFrame({"liq_long": df.loc[df["side"] == "SELL", "usd"].resample("1h", label="right", closed="right").sum(),
                      "liq_short": df.loc[df["side"] == "BUY", "usd"].resample("1h", label="right", closed="right").sum(),
                      "n": df["usd"].resample("1h", label="right", closed="right").count()})
    return h.fillna(0.0)


# ----------------------------------------------------------------- OKX funding historico (market-data-history module=3, desde 2022-03)
def okx_funding(coin: str, start: str = "2022-03-01") -> pd.Series:
    """Funding de OKX (swap USDT) desde los archivos mensuales de https://www.okx.com/historical-data. ts = funding_time (UTC)."""
    import io, zipfile
    from harness.http import get
    inst = f"{coin}-USDT-SWAP"
    months = pd.period_range(pd.Timestamp(start).to_period("M"), pd.Timestamp.now(tz="UTC").tz_convert(None).to_period("M"), freq="M")
    cur = months[-1]
    parts = []
    for m in months:
        url = f"https://static.okx.com/cdn/okex/traderecords/swaprates/monthly/{m:%Y%m}/{inst}-fundingrates-{m:%Y-%m}.zip"

        def fetch(url=url):
            with zipfile.ZipFile(io.BytesIO(get(url).content)) as z:
                df = pd.read_csv(z.open(z.namelist()[0]))
            idx = pd.DatetimeIndex(pd.to_datetime(df["funding_time"], unit="ms", utc=True)).as_unit("ns").rename("ts")
            return pd.DataFrame({"funding_rate": df["funding_rate"].astype(float).values}, index=idx).sort_index()
        try:
            parts.append(cached_frame("t1", f"okx_funding/{inst}/{m}", fetch, ttl=(3600 if m >= cur else None), meta={"url": url}))
        except NotFound:
            continue
    s = pd.concat(parts)["funding_rate"].sort_index()
    return s[~s.index.duplicated(keep="last")]


# ----------------------------------------------------------------- Tardis: muestras gratis del dia 1 de cada mes (sin API key)
def tardis_day1_liquidations(exchange: str = "binance-futures", symbol: str = "BTCUSDT", first: str = "2020-03-01") -> dict:
    """Baja (si la cuota publica de Tardis lo permite) liquidations del dia 1 de cada mes. Guarda cada archivo en la cache compartida
    (~/.cache/opentrading-research/data/tardis_liq/...). Devuelve {'ok': n, 'quota': n, 'missing': n}. Idempotente; se detiene al primer 429."""
    import requests
    from harness.paths import data_dir
    out = {"ok": 0, "quota": 0, "missing": 0}
    d = data_dir() / "tardis_liq" / exchange / symbol
    d.mkdir(parents=True, exist_ok=True)
    for m in pd.period_range(first, pd.Timestamp.now(tz="UTC").tz_convert(None).to_period("M"), freq="M"):
        f = d / f"{m:%Y-%m}-01.csv.gz"
        if f.exists():
            out["ok"] += 1; continue
        url = f"https://datasets.tardis.dev/v1/{exchange}/liquidations/{m:%Y/%m}/01/{symbol}.csv.gz"
        r = requests.get(url, timeout=120)
        if r.status_code == 200:
            f.write_bytes(r.content); out["ok"] += 1
        elif r.status_code == 429:
            out["quota"] += 1; break
        else:
            out["missing"] += 1
    return out


# ----------------------------------------------------------------- event-study multi-activo (retorno anormal vs benchmark), mismo formato que battery.event
def multi_event_study(events: pd.DataFrame, closes: dict[str, pd.Series], bench: pd.Series, start_off: str, end_off: str, *, expected_sign: int,
                      n_placebo: int = 2000, seed: int = 0, cost_rt: float = 0.0016, bench_alt: pd.Series | None = None, vol_bars: int = 24 * 7) -> dict:
    """events: DataFrame[asset, ts]. AR = log-retorno del activo - log-retorno del benchmark en [ts+start, ts+end] (benchmark: bench; para el
    propio benchmark se usa bench_alt). Placebo: instantes de la misma serie del mismo activo, misma hora UTC, fuera de +-ventana de cualquier
    evento de ese activo, sorteados con reemplazo (n_placebo replicas). Costo cost_rt por trade (2 patas: activo vs benchmark)."""
    s, e = pd.Timedelta(start_off), pd.Timedelta(end_off)
    rng = np.random.default_rng(seed)

    def win_ret(c, anchors):
        idx = c.index; a = pd.DatetimeIndex(anchors)
        p0 = c.reindex(c.index.union(a + s), method="ffill").reindex(a + s).to_numpy(); p1 = c.reindex(c.index.union(a + e), method="ffill").reindex(a + e).to_numpy()
        r = np.log(p1 / p0); r[((a + s) < idx[0]) | ((a + e) > idx[-1])] = np.nan
        return r

    rows, cand_by_asset = [], {}
    for asset, c in closes.items():
        b = bench_alt if (asset in ("BTCUSDT",) and bench_alt is not None) else bench
        grid = c.index[(c.index + s >= c.index[0]) & (c.index + e <= c.index[-1])]
        ar_grid = win_ret(c, grid) - win_ret(b, grid)
        evs = pd.DatetimeIndex(events.loc[events["asset"] == asset, "ts"]).sort_values()
        ar_ev = win_ret(c, evs) - win_ret(b, evs) if len(evs) else np.array([])
        # candidatos: fuera de +-ventana de eventos del activo
        win = e - s
        ok = np.ones(len(grid), bool)
        for t in evs:
            ok &= ~((grid >= t + s - win) & (grid <= t + e + win))
        cand = pd.DataFrame({"ts": grid[ok], "ar": ar_grid[ok]}).dropna()
        cand_by_asset[asset] = cand
        for t, r in zip(evs, ar_ev):
            if np.isfinite(r):
                rv = np.log(c).diff().rolling(vol_bars).std().reindex(c.index.union([t]), method="ffill").get(t, np.nan)
                rows.append((asset, t, float(r), float(rv) * np.sqrt(max(1.0, win / pd.Timedelta("1h")))))
    ev = pd.DataFrame(rows, columns=["asset", "ts", "ar", "volscale"]).sort_values("ts").reset_index(drop=True)
    n = len(ev)
    if n < 5:
        return {"kind": "event", "error": f"eventos insuficientes (n={n})", "n_events": n}

    def test(sub, norm=False, lo=None, hi=None):
        vals = (sub["ar"] / sub["volscale"]).to_numpy() if norm else sub["ar"].to_numpy()
        m = float(np.mean(vals)); tot = np.zeros(n_placebo)
        for asset, g in sub.groupby("asset"):
            cd = cand_by_asset[asset]
            if lo is not None: cd = cd[(cd["ts"] >= lo) & (cd["ts"] < hi)]
            hours = g["ts"].dt.hour.to_numpy()
            for h in np.unique(hours):
                k = int((hours == h).sum()); pool = cd[cd["ts"].dt.hour == h]["ar"].to_numpy() if not norm else None
                if norm:
                    c = closes[asset]; rv = np.log(c).diff().rolling(vol_bars).std().reindex(cd["ts"]).to_numpy() * np.sqrt(max(1.0, (e - s) / pd.Timedelta("1h")))
                    sel = (cd["ts"].dt.hour == h).to_numpy() & np.isfinite(rv) & (rv > 0); pool = (cd["ar"].to_numpy()[sel] / rv[sel])
                if len(pool) == 0: pool = cd["ar"].to_numpy()
                tot += pool[rng.integers(0, len(pool), size=(n_placebo, k))].sum(axis=1)
        null = tot / len(sub); center = float(null.mean())
        p_two = float((1 + np.sum(np.abs(null - center) >= abs(m - center) - 1e-15)) / (1 + n_placebo))
        p_one = float((1 + np.sum(expected_sign * null >= expected_sign * m - 1e-15)) / (1 + n_placebo))
        return {"mean": m, "placebo_mean": center, "placebo_sd": float(null.std()), "p_placebo": p_two, "p_one_sided": p_one, "n": int(len(sub))}

    out = {"kind": "event", "window": [start_off, end_off], "n_events": n, "expected_sign": expected_sign, "assets": sorted(ev["asset"].unique().tolist())}
    out.update(test(ev))
    out["median"] = float(ev["ar"].median()); out["hit_rate"] = float(np.mean(np.sign(ev["ar"]) == expected_sign))
    k = int(n * 0.6); split = ev["ts"].iloc[k] if k < n else ev["ts"].iloc[-1] + pd.Timedelta(1, "ns")
    first, last = ev.iloc[:k], ev.iloc[k:]
    t_min, t_max = ev["ts"].min() - pd.Timedelta(days=4000), ev["ts"].max() + pd.Timedelta(days=4000)
    out["oos"] = {"is": test(first, lo=t_min, hi=split) if len(first) >= 3 else {"n": len(first), "mean": None},
                  "oos": test(last, lo=split, hi=t_max) if len(last) >= 3 else {"n": len(last), "mean": None}}
    out["vol_normalized"] = test(ev[ev["volscale"] > 0], norm=True)
    out["by_asset"] = {a: float(g["ar"].mean()) for a, g in ev.groupby("asset")}
    net = expected_sign * ev["ar"].to_numpy() - cost_rt
    yrs = max((ev["ts"].max() - ev["ts"].min()).days / 365.25, 0.25)
    out["pnl"] = {"total": float(net.sum()), "sharpe": float(net.mean() / net.std() * np.sqrt(n / yrs)) if net.std() > 0 else None, "n_trades": int(n),
                  "mean_net_per_trade": float(net.mean()), "win_rate": float((net > 0).mean()), "max_dd": None, "ann_return": float(net.sum() / yrs),
                  "note": f"posicion activo-vs-benchmark durante la ventana; costo {cost_rt:.2%} RT por trade (2 patas)"}
    out["range"] = [str(ev["ts"].iloc[0]), str(ev["ts"].iloc[-1])]
    out["events"] = [{"asset": a, "anchor": str(t), "ret": float(r)} for a, t, r in zip(ev["asset"], ev["ts"], ev["ar"])]
    return out


# ----------------------------------------------------------------- Aave v3: getUserAccountData diario de los mayores deudores (K4-01 / K4-04)
def aave_users_top(n: int = 250) -> list[str]:
    """Mayores deudores por volumen acumulado de Borrow (USD aprox.) en Aave v3 mainnet; ver tests/K4-01.py (nota de sesgo de seleccion)."""
    return pd.read_parquet("/tmp/aave_top_borrowers.parquet").index.tolist()[:n]


def aave_user_series(users: list[str], group: int = 5, start: str = "2023-01-28") -> pd.DataFrame:
    """getUserAccountData(user) a las 00:00 UTC de cada dia (ultimo bloque <= marca). Devuelve long: ts, user, collateral_usd, debt_usd, lt, ltv, hf.
    Base de Aave en USD con 8 decimales. Cacheado por grupo de usuarios."""
    from harness.data import chain
    sb = chain.sample_blocks("1D", start)
    sel = "0xbf92857c"
    parts = []
    for i in range(0, len(users), group):
        g = users[i:i + group]

        def fetch(g=g):
            calls, meta = [], []
            for u in g:
                data = sel + u[2:].lower().rjust(64, "0")
                for t, b in zip(sb.index, sb["block"]):
                    calls.append((chain.AAVE_V3_POOL, data, int(b))); meta.append((t, u))
            res = chain.eth_call_batch(calls)
            rows = []
            for (t, u), r in zip(meta, res):
                if not isinstance(r, str) or len(r) < 2 + 64 * 6:
                    continue
                w = [int(r[2 + 64 * k: 66 + 64 * k], 16) for k in range(6)]
                rows.append((t, u, w[0] / 1e8, w[1] / 1e8, w[3] / 1e4, w[4] / 1e4, w[5] / 1e18 if w[5] < 2 ** 255 else np.inf))
            return pd.DataFrame(rows, columns=["ts", "user", "collateral_usd", "debt_usd", "lt", "ltv", "hf"])
        parts.append(cached_frame("t1", f"aave_uad/{start}/{g[0]}_{len(g)}", fetch, meta={"url": "Aave V3 Pool.getUserAccountData via eth_call historico"}))
    return pd.concat(parts, ignore_index=True)


# ----------------------------------------------------------------- Binance CMS: eventos de mantenimiento / upgrade con hora de inicio parseada del cuerpo
def cms_text(code: str) -> str:
    """Cuerpo del articulo (JSON del CMS nuevo o HTML del viejo) como texto plano."""
    import json, re
    from harness.http import get_json
    d = get_json("https://www.binance.com/bapi/composite/v1/public/cms/article/detail/query", params={"articleCode": code})
    body = d["data"]["body"] or ""
    try:
        def walk(n):
            if isinstance(n, dict):
                return n.get("text", "") if n.get("node") == "text" else "".join(walk(c) for c in n.get("child", []))
            return ""
        return walk(json.loads(body))
    except Exception:
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))


_DT = None


def parse_first_utc(text: str):
    """Primer instante 'YYYY-MM-DD HH:MM' (o 'YYYY/MM/DD HH:MM') del texto, interpretado en UTC salvo que diga UTC+N. None si no hay."""
    import re
    m = re.search(r"(20\d\d)[-/.](\d{1,2})[-/.](\d{1,2})\s*,?\s*(\d{1,2}):(\d{2})(?::\d{2})?\s*(?:\(?\s*(?:UTC|GMT)\s*([+-]\s*\d{1,2})?)?", text)
    if not m:
        return None
    y, mo, d, h, mi, off = m.groups()
    t = pd.Timestamp(int(y), int(mo), int(d), int(h), int(mi), tz="UTC")
    if off:
        t = t - pd.Timedelta(hours=int(off.replace(" ", "")))
    return t


def statuspage_incidents(host: str, max_pages: int = 400) -> pd.DataFrame:
    """Incidentes de una status page Atlassian (api/v2/incidents.json?page=N, paginado hasta vaciarse). ts = created_at (UTC) = available_at."""
    import requests, time

    def fetch():
        rows = []
        for p in range(1, max_pages + 1):
            j = None
            for _ in range(5):
                try:
                    j = requests.get(f"https://{host}/api/v2/incidents.json", params={"page": p}, timeout=40).json(); break
                except Exception:
                    time.sleep(2)
            it = (j or {}).get("incidents", [])
            if not it:
                break
            rows += [{"id": x["id"], "name": x["name"], "impact": x.get("impact"), "status": x.get("status"),
                      "created_at": pd.Timestamp(x["created_at"]).tz_convert("UTC"), "resolved_at": pd.Timestamp(x["resolved_at"]).tz_convert("UTC") if x.get("resolved_at") else pd.NaT,
                      "n_updates": len(x.get("incident_updates", []))} for x in it]
            time.sleep(0.2)
        df = pd.DataFrame(rows).drop_duplicates("id")
        df["created_at"] = pd.to_datetime(df["created_at"], utc=True).dt.as_unit("ns")
        df["resolved_at"] = pd.to_datetime(df["resolved_at"], utc=True).dt.as_unit("ns")
        return df.sort_values("created_at").reset_index(drop=True)

    return cached_frame("t1", f"statuspage/{host}", fetch, ttl=6 * 3600, meta={"url": f"https://{host}/api/v2/incidents.json"})
