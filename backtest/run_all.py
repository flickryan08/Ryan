"""Run every strategy: fixed textbook parameters, in-sample best, and walk-forward OOS.

Usage:  python -m backtest.run_all            (from repo root)
Writes results/summary.csv, results/yearly_oos.csv, results/wf_choices.csv and prints tables.
"""
from __future__ import annotations

import itertools
from pathlib import Path

import pandas as pd

from . import engine, strategies as S
from .data import SECTORS, load_panel
from .walkforward import walk_forward

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
TICKERS = ["SPY", "QQQ", "IWM", "EFA", "TLT", "SHY", "GLD", *SECTORS]
OOS_START = 2004          # first walk-forward year; every ETF used has >=1y history by then
COST_BPS = 5.0            # per side
STRESS_BPS = 15.0


def grid(**kw):
    keys = list(kw)
    return [dict(zip(keys, v)) for v in itertools.product(*kw.values())]


STRATS = {
    # name: (function, textbook default params, walk-forward grid)
    "Buy & hold SPY": (S.buy_hold, {"ticker": "SPY"}, [{"ticker": "SPY"}]),
    "Buy & hold QQQ": (S.buy_hold, {"ticker": "QQQ"}, [{"ticker": "QQQ"}]),
    "SPY 200d trend -> cash": (S.sma_trend, {"n": 200},
                               grid(n=[50, 100, 150, 200, 250], band=[0.0, 0.02])),
    "SPY 200d trend -> TLT": (S.sma_trend, {"n": 200, "alt": "TLT"},
                              grid(n=[50, 100, 150, 200, 250], band=[0.0, 0.02], alt=["TLT"])),
    "RSI(2) swing SPY": (S.rsi2_swing, {"entry": 10},
                         grid(entry=[5, 10, 15, 20, 25], exit_rule=["sma5", "rsi70"], trend=[True, False])),
    "RSI(2) swing QQQ": (S.rsi2_swing, {"ticker": "QQQ", "entry": 10},
                         grid(ticker=["QQQ"], entry=[5, 10, 15, 20, 25], exit_rule=["sma5", "rsi70"], trend=[True, False])),
    "RSI(2) swing ETF basket": (S.rsi2_basket, {"entry": 10, "slots": 3},
                                grid(entry=[5, 10, 20], slots=[2, 3, 5], exit_rule=["sma5", "rsi70"])),
    "Sector momentum (top3, 6m, trend filter)": (S.sector_momentum, {"lookback": 6, "top": 3},
                                                 grid(lookback=[3, 6, 9, 12], top=[1, 2, 3, 4], trend_filter=[True, False])),
    "Sector momentum -> TLT when risk-off": (S.sector_momentum, {"lookback": 6, "top": 3, "alt": "TLT"},
                                             grid(lookback=[3, 6, 9, 12], top=[1, 2, 3, 4], alt=["TLT"])),
    "Dual momentum SPY/EFA/TLT": (S.dual_momentum, {"lookback": 12},
                                  grid(lookback=[3, 6, 9, 12])),
    "Donchian breakout SPY": (S.donchian, {"entry": 50, "exit": 20},
                              grid(entry=[20, 50, 100, 200], exit=[10, 20, 50])),
    "Trend + dip-buying SPY": (S.trend_plus_dips, {"n": 200, "entry": 10},
                               grid(n=[100, 150, 200], entry=[5, 10, 20])),
}


def window(r: pd.Series, start=f"{OOS_START}-01-01"):
    return r[r.index >= start]


def exposure(W):
    return W.abs().sum(axis=1).shift(1)


def main():
    OUT.mkdir(exist_ok=True)
    panel = load_panel(TICKERS)
    spy = engine.run(panel, S.buy_hold(panel, "SPY"), COST_BPS).returns
    spy_years = engine.yearly(window(spy))
    rows, yearly, choices = [], {"SPY": spy_years}, []
    for name, (func, default, g) in STRATS.items():
        print(f"running {name} ...", flush=True)
        # (a) textbook defaults, fixed before looking at results
        Wd = func(panel, **default)
        rd = engine.run(panel, Wd, COST_BPS)
        rd_s = engine.run(panel, Wd, STRESS_BPS)
        m = engine.metrics(window(rd.returns), rd.trades, rd.turnover, exposure(Wd))
        m.update(strategy=name, mode="fixed default", params=str(default),
                 CAGR_15bps=engine.metrics(window(rd_s.returns))["CAGR"])
        rows.append(m)
        # full-history version for SPY-only strategies (back to 1994)
        live = Wd.abs().sum(axis=1).cumsum() > 0
        first = Wd.index[live.values.argmax()] if live.any() else None
        if first is not None and first.year < OOS_START - 2:
            fh = engine.metrics(rd.returns[rd.returns.index > first], rd.trades, rd.turnover, exposure(Wd))
            fh.update(strategy=name, mode="fixed default, full history", params=str(default))
            rows.append(fh)
        # (b) walk-forward OOS
        res, ch, runs = walk_forward(panel, func, g, OOS_START, COST_BPS)
        res_s, _, _ = walk_forward(panel, func, g, OOS_START, STRESS_BPS)
        oos = window(res.returns)
        m = engine.metrics(oos, res.trades, res.turnover, exposure(res.weights))
        m.update(strategy=name, mode="walk-forward OOS", params="re-chosen yearly",
                 CAGR_15bps=engine.metrics(window(res_s.returns))["CAGR"])
        rows.append(m)
        yearly[name] = engine.yearly(oos)
        ch["strategy"] = name
        choices.append(ch)
        # (c) in-sample best over the same window: the number you should NOT trust
        best = max(runs, key=lambda x: engine.metrics(window(x[2].fillna(0)))["Sharpe"])
        m = engine.metrics(window(best[2].fillna(0)))
        m.update(strategy=name, mode="in-sample best (overfit)", params=str(best[0]))
        rows.append(m)

    df = pd.DataFrame(rows)
    cols = ["strategy", "mode", "params", "start", "end", "years", "CAGR", "CAGR_15bps", "vol", "Sharpe",
            "Sortino", "maxDD", "Calmar", "total_x", "trades", "trades_per_yr", "win_rate", "avg_trade",
            "avg_days", "exposure", "turnover_yr"]
    df = df[[c for c in cols if c in df]]
    df.to_csv(OUT / "summary.csv", index=False, float_format="%.4f")
    yr = pd.DataFrame(yearly)
    yr.to_csv(OUT / "yearly_oos.csv", float_format="%.4f")
    pd.concat(choices).to_csv(OUT / "wf_choices.csv", index=False)
    beat = {k: (yr[k] > yr["SPY"]).mean() for k in yr if k != "SPY"}
    pd.Series(beat, name="pct_years_beat_SPY").to_csv(OUT / "years_beating_spy.csv")
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    show = df[df["mode"] != "fixed default, full history"]
    print(show[["strategy", "mode", "CAGR", "CAGR_15bps", "Sharpe", "maxDD", "trades", "win_rate", "exposure"]]
          .to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    print(df[df["mode"] == "fixed default, full history"][["strategy", "start", "CAGR", "Sharpe", "maxDD", "trades", "win_rate"]]
          .to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    print(pd.Series(beat).round(2).to_string())


if __name__ == "__main__":
    main()
