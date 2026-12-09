"""Round 2: factors, small caps, stock picking and congressional trades.

Usage:  python -m backtest.round2      (from repo root; ~2 minutes)
Writes results/round2_*.csv and prints the tables used in RESULTS_ROUND2.md.

Sections
  A. Fama-French factor premia 1963-2026 (survivorship-free, long-short, before costs)
  B. Tradable factor ETFs (small cap, micro cap, value, growth, momentum, quality,
     low volatility, equal weight) vs SPY, plus walk-forward factor-rotation strategies
  C. Stock-level signals on a 71-stock universe 2013-2026 (momentum, short-term reversal,
     low volatility, earnings-gap drift), benchmarked against an equal-weight portfolio
     of the SAME stocks so that survivorship bias cancels out
  D. Copying US Senators' stock purchases 2014-2020 (+ a 2026 House/Senate check)
"""
from __future__ import annotations

import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import engine
from . import strategies as S
from .data import load_panel, STOCK_DIR, ROOT
from .walkforward import walk_forward

OUT = ROOT / "results"
ETF_COST = 5.0
STOCK_COST = 10.0
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 30)


def fmt(df):
    return df.to_string(float_format=lambda x: f"{x:.3f}")


def summarize(name, ret, res=None, W=None, start=None, end=None):
    r = ret
    if start is not None:
        r = r[r.index >= start]
    if end is not None:
        r = r[r.index <= end]
    m = engine.metrics(r, None if res is None else res.trades, None if res is None else res.turnover,
                       None if W is None else W.abs().sum(axis=1).shift(1))
    m["strategy"] = name
    return m


# =========================================================================== A
def section_a():
    ff = pd.read_csv(ROOT / "data/macro/ff5_mom_monthly.csv", parse_dates=["date"]).set_index("date") / 100
    ff["MKT"] = ff["MKT_RF"] + ff["RF"]
    rows = []
    periods = {"1963-2026": ("1963", "2026"), "1963-1999": ("1963", "1999"), "2000-2026": ("2000", "2026"),
               "2010-2026": ("2010", "2026")}
    names = {"MKT_RF": "Market minus T-bills", "SMB": "Small minus big (size)", "HML": "Value minus growth",
             "RMW": "Profitable minus unprofitable (quality)", "CMA": "Conservative minus aggressive investment",
             "Mom": "Winners minus losers (momentum)"}
    for f, label in names.items():
        row = {"factor": label}
        for p, (a, b) in periods.items():
            x = ff.loc[a:b, f]
            row[f"{p} ann. return"] = (1 + x).prod() ** (12 / len(x)) - 1
            row[f"{p} Sharpe"] = x.mean() / x.std() * np.sqrt(12)
        rows.append(row)
    df = pd.DataFrame(rows).set_index("factor")
    df.to_csv(OUT / "round2_A_ff_factors.csv", float_format="%.4f")
    print("\n=== A. Fama-French long-short factor premia (before costs) ===")
    print(fmt(df))
    return df


# =========================================================================== B
FACTOR_ETFS = {
    "IJR": "S&P 600 small cap", "IWC": "Micro cap", "IWN": "Russell 2000 value", "IWO": "Russell 2000 growth",
    "VBR": "Small cap value (Vanguard)", "MDY": "S&P 400 mid cap", "RSP": "S&P 500 equal weight",
    "VTV": "Large value", "VUG": "Large growth", "IWD": "Russell 1000 value", "IWF": "Russell 1000 growth",
    "SPHQ": "S&P 500 quality", "QUAL": "MSCI quality", "MTUM": "MSCI momentum", "VLUE": "MSCI value",
    "USMV": "Min volatility", "SPLV": "S&P 500 low volatility", "QQQ": "Nasdaq 100", "IWM": "Russell 2000",
}


def factor_rotation(panel, universe, lookback=12, top=2, trend=False):
    """Monthly: hold the `top` ETFs (among those trading) with the best trailing `lookback`-month return.
    With trend=True go to cash when SPY is below its 200-day average."""
    c = panel["close"][list(universe)]
    mom = c / c.shift(21 * lookback) - 1
    spy = panel["close"]["SPY"]
    risk_on = spy > spy.rolling(200).mean()
    me = S._month_end_mask(c.index)
    rows = S._empty(panel) * np.nan
    for d in c.index[me.values]:
        m = mom.loc[d].dropna()
        if len(m) < top:
            continue
        rows.loc[d] = 0.0
        if trend and not risk_on.loc[d]:
            continue
        rows.loc[d, m.nlargest(top).index] = 1.0 / top
    return rows.ffill().fillna(0.0)


def static_mix(panel, weights: dict):
    W = S._empty(panel)
    for t, w in weights.items():
        W[t] = w * panel["close"][t].notna()
    return W


def section_b():
    tick = ["SPY", *FACTOR_ETFS]
    panel = load_panel(tick)
    spy = engine.run(panel, S.buy_hold(panel, "SPY"), ETF_COST).returns
    rows = []
    for t, label in FACTOR_ETFS.items():
        r = engine.run(panel, S.buy_hold(panel, t), ETF_COST).returns
        first = panel["close"][t].first_valid_index() + pd.Timedelta(days=5)
        m = summarize(f"{t} - {label}", r, start=first)
        ms = summarize("SPY", spy, start=first)
        m.update(SPY_CAGR=ms["CAGR"], excess_vs_SPY=m["CAGR"] - ms["CAGR"], SPY_maxDD=ms["maxDD"])
        rows.append(m)
    df = pd.DataFrame(rows)[["strategy", "start", "years", "CAGR", "SPY_CAGR", "excess_vs_SPY", "Sharpe", "maxDD", "SPY_maxDD"]]
    df.to_csv(OUT / "round2_B_factor_etfs.csv", index=False, float_format="%.4f")
    print("\n=== B1. Factor ETFs buy & hold vs SPY over each ETF's own life (5 bps) ===")
    print(df.to_string(index=False, float_format=lambda x: f"{x:.3f}"))

    # B2. strategies, common window 2004+ (walk-forward from 2007 so there is 3y of training)
    long_hist = ["IJR", "IWN", "IWO", "MDY", "RSP", "VTV", "VUG", "IWD", "IWF", "SPHQ", "QQQ", "IWM", "VBR"]
    grid = [dict(universe=tuple(long_hist), lookback=l, top=k, trend=tr)
            for l, k, tr in itertools.product([3, 6, 12], [1, 2, 3], [False, True])]
    strat = {
        "Factor-ETF momentum rotation": (factor_rotation, grid[0], grid),
        "Small-cap value (IWN) buy & hold": (S.buy_hold, {"ticker": "IWN"}, [{"ticker": "IWN"}]),
        "Equal-weight S&P (RSP) buy & hold": (S.buy_hold, {"ticker": "RSP"}, [{"ticker": "RSP"}]),
        "50% QQQ / 50% small-cap value": (static_mix, {"weights": {"QQQ": 0.5, "IWN": 0.5}},
                                          [{"weights": {"QQQ": 0.5, "IWN": 0.5}}]),
        "Small-cap value with 200d trend filter": (S.sma_trend, {"ticker": "IWN", "n": 200},
                                                   [{"ticker": "IWN", "n": n} for n in (100, 150, 200)]),
        "QQQ with 200d trend filter": (S.sma_trend, {"ticker": "QQQ", "n": 200},
                                       [{"ticker": "QQQ", "n": n} for n in (100, 150, 200)]),
        "QQQ trend + dip-buying": (S.trend_plus_dips, {"ticker": "QQQ", "n": 200, "entry": 10},
                                   [{"ticker": "QQQ", "n": n, "entry": e} for n in (150, 200) for e in (5, 10, 20)]),
        "Buy & hold SPY": (S.buy_hold, {"ticker": "SPY"}, [{"ticker": "SPY"}]),
        "Buy & hold QQQ": (S.buy_hold, {"ticker": "QQQ"}, [{"ticker": "QQQ"}]),
    }
    rows, yearly = [], {}
    for name, (f, default, g) in strat.items():
        res, ch, _ = walk_forward(panel, f, g, oos_start=2007, cost_bps=ETF_COST)
        m = summarize(name, res.returns, res, res.weights, start="2007-01-01")
        m["mode"] = "walk-forward OOS 2007-2026"
        rows.append(m)
        yearly[name] = engine.yearly(res.returns[res.returns.index >= "2007-01-01"])
        if name == "Factor-ETF momentum rotation":
            ch.to_csv(OUT / "round2_B_rotation_choices.csv", index=False)
    df2 = pd.DataFrame(rows)
    cols = ["strategy", "CAGR", "Sharpe", "maxDD", "trades", "win_rate", "exposure"]
    df2[cols].to_csv(OUT / "round2_B_strategies.csv", index=False, float_format="%.4f")
    yr = pd.DataFrame(yearly)
    yr.to_csv(OUT / "round2_B_yearly.csv", float_format="%.4f")
    print("\n=== B2. ETF strategies, walk-forward OOS 2007-2026 (5 bps) ===")
    print(df2[cols].to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    beat = {k: (yr[k] > yr["Buy & hold SPY"]).mean() for k in yr}
    print(pd.Series(beat, name="share of years beating SPY").round(2).to_string())
    return df, df2


# =========================================================================== C
def stock_universe():
    return sorted(p.stem for p in STOCK_DIR.glob("*.csv") if not p.stem.startswith("_"))


def xs_rank_portfolio(panel, universe, score, top_frac=0.2, rebalance="M", min_names=20):
    """Hold the top `top_frac` of `universe` by `score` (DataFrame), equal weight, rebalanced monthly or weekly."""
    idx = panel["close"].index
    if rebalance == "M":
        mask = S._month_end_mask(idx)
    else:
        mask = pd.Series(idx.dayofweek == 4, index=idx)  # weekly, Friday close
    rows = S._empty(panel) * np.nan
    sc = score[list(universe)]
    for d in idx[mask.values]:
        s = sc.loc[d].dropna()
        if len(s) < min_names:
            continue
        k = max(1, int(round(len(s) * top_frac)))
        rows.loc[d] = 0.0
        rows.loc[d, s.nlargest(k).index] = 1.0 / k
    return rows.ffill().fillna(0.0)


def equal_weight(panel, universe):
    return xs_rank_portfolio(panel, universe, panel["close"][list(universe)] * 0 + 1, top_frac=1.0)


def momentum_score(panel, universe, lookback=12, skip=1):
    c = panel["close"][list(universe)]
    return c.shift(21 * skip) / c.shift(21 * lookback) - 1


def reversal_score(panel, universe, days=5):
    c = panel["close"][list(universe)]
    return -(c / c.shift(days) - 1)   # biggest losers score highest


def lowvol_score(panel, universe, days=126):
    r = panel["close"][list(universe)].pct_change()
    return -r.rolling(days).std()


def earnings_gap(panel, universe, gap=0.05, vol_mult=2.0, hold=40, direction=1):
    """Event strategy: buy after a day with an open gap >= `gap` (sign by direction) on volume >= vol_mult x
    its 50-day average (mostly earnings days), hold `hold` days. Equal weight across open events."""
    o, c = panel["open"][list(universe)], panel["close"][list(universe)]
    v = panel["volume"][list(universe)] if "volume" in panel else None
    g = o / c.shift(1) - 1
    day_ret = c / c.shift(1) - 1
    vol_ok = (v >= vol_mult * v.rolling(50).mean().shift(1)) if v is not None else True
    trig = ((direction * g >= gap) & (direction * day_ret >= gap) & vol_ok).fillna(False)
    held = trig.astype(float).rolling(hold, min_periods=1).max() > 0
    n = held.sum(axis=1).replace(0, np.nan)
    Wsub = held.div(n, axis=0).fillna(0.0)
    W = S._empty(panel)
    W[list(universe)] = Wsub
    return W


def section_c():
    uni = stock_universe()
    panel = load_panel(["SPY", *uni])
    panel["volume"] = pd.DataFrame({t: pd.read_csv(STOCK_DIR / f"{t}.csv", parse_dates=["date"]).set_index("date")["volume"]
                                    for t in uni}).reindex(panel["close"].index)
    start = "2015-01-01"   # 1y+ of history for every signal, walk-forward from 2016
    spy = engine.run(panel, S.buy_hold(panel, "SPY"), ETF_COST).returns
    ew_W = equal_weight(panel, uni)
    ew = engine.run(panel, ew_W, STOCK_COST)

    def mom(panel, lookback=12, skip=1, top_frac=0.2):
        return xs_rank_portfolio(panel, uni, momentum_score(panel, uni, lookback, skip), top_frac)

    def rev(panel, days=5, top_frac=0.2):
        return xs_rank_portfolio(panel, uni, reversal_score(panel, uni, days), top_frac, rebalance="W")

    def lowvol(panel, days=126, top_frac=0.2):
        return xs_rank_portfolio(panel, uni, lowvol_score(panel, uni, days), top_frac)

    def gapup(panel, gap=0.05, vol_mult=2.0, hold=40):
        return earnings_gap(panel, uni, gap, vol_mult, hold, 1)

    def gapdown(panel, gap=0.05, vol_mult=2.0, hold=20):
        return earnings_gap(panel, uni, gap, vol_mult, hold, -1)

    def mom_trend(panel, lookback=12, skip=1, top_frac=0.2):
        W = mom(panel, lookback, skip, top_frac)
        spy_c = panel["close"]["SPY"]
        on = (spy_c > spy_c.rolling(200).mean()).astype(float)
        return W.mul(on, axis=0)

    strat = {
        "Equal-weight all 71 stocks (benchmark)": (lambda p: ew_W, [{}]),
        "Momentum: top 20% by 12-1 month return": (mom, [dict(lookback=l, skip=1, top_frac=f) for l in (6, 9, 12) for f in (0.1, 0.2, 0.3)]),
        "Momentum + SPY 200d trend filter": (mom_trend, [dict(lookback=l, skip=1, top_frac=f) for l in (6, 9, 12) for f in (0.1, 0.2, 0.3)]),
        "Short-term reversal: buy last week's losers": (rev, [dict(days=d, top_frac=f) for d in (5, 10, 21) for f in (0.1, 0.2)]),
        "Low volatility: calmest 20%": (lowvol, [dict(days=d, top_frac=f) for d in (63, 126, 252) for f in (0.2, 0.3)]),
        "Earnings-gap-up drift": (gapup, [dict(gap=g, vol_mult=v, hold=h) for g in (0.03, 0.05, 0.08) for v in (1.5, 2.5) for h in (20, 40, 60)]),
        "Earnings-gap-down bounce": (gapdown, [dict(gap=g, vol_mult=v, hold=h) for g in (0.05, 0.08) for v in (1.5, 2.5) for h in (5, 10, 20)]),
    }
    rows, yearly = [], {"SPY": engine.yearly(spy[spy.index >= "2016-01-01"]),
                        "EW universe": engine.yearly(ew.returns[ew.returns.index >= "2016-01-01"])}
    for name, (f, g) in strat.items():
        res, ch, _ = walk_forward(panel, f, g, oos_start=2016, cost_bps=STOCK_COST, min_train_years=1)
        m = summarize(name, res.returns, res, res.weights, start="2016-01-01")
        rows.append(m)
        yearly[name] = engine.yearly(res.returns[res.returns.index >= "2016-01-01"])
    rows.append(summarize("Buy & hold SPY", spy, start="2016-01-01"))
    df = pd.DataFrame(rows)
    cols = ["strategy", "CAGR", "Sharpe", "maxDD", "trades", "win_rate", "avg_days", "exposure", "turnover_yr"]
    df[cols].to_csv(OUT / "round2_C_stock_signals.csv", index=False, float_format="%.4f")
    pd.DataFrame(yearly).to_csv(OUT / "round2_C_yearly.csv", float_format="%.4f")
    print("\n=== C. Stock-level signals on 71 stocks, walk-forward OOS 2016-2026 (10 bps) ===")
    print(df[cols].to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    return df


# =========================================================================== D
RENAMES = {"FB": "META"}


def senate_trades():
    x = pd.DataFrame(json.load(open(ROOT / "data/congress_senate_2012_2020.json")))
    x = x[(x.asset_type == "Stock") & x.ticker.str.match(r"^[A-Z.]{1,5}$", na=False)].copy()
    x["ticker"] = x.ticker.replace(RENAMES)
    x["td"] = pd.to_datetime(x.transaction_date, format="%m/%d/%Y", errors="coerce")
    x["side"] = np.where(x.type == "Purchase", 1, np.where(x.type.str.startswith("Sale"), -1, 0))
    return x[(x.side != 0) & x.td.notna()]


def follow_trades(panel, events: pd.DataFrame, hold=63, side=1):
    """events: columns ticker, entry_date (first date the trade is public). Buy at the next open, hold `hold`
    trading days, equal weight across all open positions."""
    idx = panel["close"].index
    held = pd.DataFrame(False, index=idx, columns=panel["close"].columns)
    for t, d in zip(events.ticker, events.entry_date):
        if t not in held.columns:
            continue
        i = idx.searchsorted(d)          # signal known at close of this day (or next trading day)
        if i >= len(idx):
            continue
        held.iloc[i:i + hold, held.columns.get_loc(t)] = True
    held &= panel["close"].notna()
    W = held.div(held.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    return W.astype(float)


def section_d():
    uni = stock_universe()
    panel = load_panel(["SPY", *uni])
    x = senate_trades()
    buys = x[(x.side == 1) & (x.td >= "2014-01-01")].copy()
    cover = buys.ticker.isin(uni).mean()
    # The STOCK Act allows up to 45 days to disclose; this dataset has no filing date, so assume the trade
    # became public 45 days after the transaction (median real delay is shorter; this avoids lookahead).
    buys["entry_date"] = buys.td + pd.Timedelta(days=45)
    spy = engine.run(panel, S.buy_hold(panel, "SPY"), ETF_COST).returns
    ew_W = equal_weight(panel, uni)
    ew = engine.run(panel, ew_W, STOCK_COST).returns
    a, b = "2014-03-01", "2021-03-31"
    rows = []
    for hold in (21, 63, 126, 252):
        W = follow_trades(panel, buys, hold)
        res = engine.run(panel, W, STOCK_COST)
        m = summarize(f"Copy Senate buys, hold {hold} days (public at trade+45d)", res.returns, res, W, a, b)
        rows.append(m)
    # timing sanity check: what if you could have bought on the trade date itself (impossible in practice)?
    buys0 = buys.assign(entry_date=buys.td)
    W0 = follow_trades(panel, buys0, 63)
    r0 = engine.run(panel, W0, STOCK_COST)
    rows.append(summarize("Senate buys on the trade date, hold 63d (NOT tradable: lookahead)", r0.returns, r0, W0, a, b))
    rows.append(summarize("Equal-weight same 71 stocks", ew, None, None, a, b))
    rows.append(summarize("Buy & hold SPY", spy, None, None, a, b))
    df = pd.DataFrame(rows)
    cols = ["strategy", "start", "end", "CAGR", "Sharpe", "maxDD", "trades", "win_rate", "exposure"]
    df[cols].to_csv(OUT / "round2_D_senate.csv", index=False, float_format="%.4f")
    print(f"\n=== D. Copying Senate stock purchases {a}..{b} (10 bps). {len(buys)} buys, "
          f"{cover:.0%} of them in the price universe ===")
    print(df[cols].to_string(index=False, float_format=lambda x: f"{x:.3f}"))

    # event study: average return after disclosure vs SPY, by horizon
    c = panel["close"]
    ev = []
    for t, d in zip(buys.ticker, buys.entry_date):
        if t not in c.columns:
            continue
        i = c.index.searchsorted(d)
        if i + 1 >= len(c.index):
            continue
        p0 = c[t].iloc[i + 1] if i + 1 < len(c) else np.nan
        s0 = c["SPY"].iloc[i + 1]
        row = {}
        for h in (21, 63, 126, 252):
            j = min(i + 1 + h, len(c) - 1)
            row[h] = (c[t].iloc[j] / p0 - 1) - (c["SPY"].iloc[j] / s0 - 1)
        ev.append(row)
    ev = pd.DataFrame(ev)
    es = pd.DataFrame({"mean excess vs SPY": ev.mean(), "median": ev.median(), "share beating SPY": (ev > 0).mean(),
                       "t-stat (naive)": ev.mean() / ev.std() * np.sqrt(len(ev))})
    es.index.name = "days after disclosure"
    es.to_csv(OUT / "round2_D_senate_event_study.csv", float_format="%.4f")
    print("\nEvent study (excess return of each copied buy vs SPY; trades overlap so t-stats are optimistic):")
    print(fmt(es))

    # 2026 House + Senate, real filing dates
    y = pd.read_csv(ROOT / "data/congress_2026_capitolstockwatch.csv", parse_dates=["filing_date", "transaction_date"])
    y = y[(y.security_type == "stock") & y.transaction_type.str.startswith("Purchase", na=False)]
    y = y.rename(columns={"filing_date": "entry_date"})
    cov26 = y.ticker.isin(uni).mean()
    W = follow_trades(panel, y, 63)
    res = engine.run(panel, W, STOCK_COST)
    r26 = summarize("Copy Congress buys 2026, hold 63d (from filing date)", res.returns, res, W, "2026-01-15", None)
    s26 = summarize("SPY", spy, None, None, "2026-01-15", None)
    e26 = summarize("EW same stocks", ew, None, None, "2026-01-15", None)
    print(f"\n2026 check ({len(y)} buys, {cov26:.0%} in universe): copy={r26['CAGR']:.3f} ann., "
          f"SPY={s26['CAGR']:.3f}, EW={e26['CAGR']:.3f}")
    return df, es


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    section_a()
    section_b()
    section_c()
    section_d()
