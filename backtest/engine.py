"""Vectorised daily portfolio backtester.

Timing convention (no lookahead):
  * A strategy returns target weights W[t] using only data available at the CLOSE of day t.
  * Orders fill at the OPEN of day t+1.
  * Overnight (close t -> open t+1) the old position W[t-1] is held; intraday on t+1
    the new position W[t] is held.
  * Unallocated weight sits in cash earning the T-bill rate (panel['cash']), if provided.
  * Costs: `cost_bps` per side on every unit of weight traded (spread + slippage;
    Robinhood charges no commission but you still pay the spread).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

TRADING_DAYS = 252


@dataclass
class Result:
    returns: pd.Series          # daily net portfolio returns
    weights: pd.DataFrame       # target weights (signal day)
    trades: pd.DataFrame        # one row per round-trip per asset
    turnover: pd.Series


def run(panel: dict, W: pd.DataFrame, cost_bps: float = 5.0) -> Result:
    close, open_, carry = panel["close"], panel["open"], panel["carry"]
    W = W.reindex(close.index).fillna(0.0)
    W = W.reindex(columns=close.columns, fill_value=0.0)
    # An asset can only be held when it has a price today.
    W = W.where(close.notna(), 0.0)

    gap = (open_ / close.shift(1) - 1).fillna(0.0)
    intra = (close / open_ - 1).fillna(0.0)
    car = carry.fillna(0.0)

    w_exec = W.shift(1).fillna(0.0)       # position held intraday on day d (decided at close d-1)
    w_prev = W.shift(2).fillna(0.0)       # position held overnight into day d
    port_gap = (w_prev * gap).sum(axis=1)
    port_intra = (w_exec * intra).sum(axis=1)
    port_carry = (w_exec * car).sum(axis=1)
    turnover = (w_exec - w_prev).abs().sum(axis=1)
    cost = turnover * cost_bps / 1e4
    cash = panel.get("cash")
    cash_ret = 0.0 if cash is None else (1 - w_exec.sum(axis=1)).clip(lower=0) * cash.reindex(close.index).fillna(0.0)
    ret = (1 + port_gap) * (1 + port_intra) - 1 + port_carry + cash_ret - cost

    trades = _trades(w_exec, w_prev, gap, intra, car, cost_bps)
    return Result(ret, W, trades, turnover)


def _trades(w_exec, w_prev, gap, intra, car, cost_bps) -> pd.DataFrame:
    rows = []
    idx = w_exec.index
    for t in w_exec.columns:
        held = (w_exec[t].values > 0)
        if not held.any():
            continue
        g, i, c = gap[t].values, intra[t].values, car[t].values
        n = len(held)
        d = 0
        while d < n:
            if held[d] and (d == 0 or not held[d - 1]):
                start = d
                growth = (1 + i[d]) * (1 + c[d])          # entry at open of `start`
                d += 1
                while d < n and held[d]:
                    growth *= (1 + g[d]) * (1 + i[d]) * (1 + c[d])
                    d += 1
                if d < n:                                    # exit at open of day d
                    growth *= (1 + g[d])
                    exit_date, open_trade = idx[d], False
                else:
                    exit_date, open_trade = idx[-1], True
                ret = growth * (1 - cost_bps / 1e4) ** 2 - 1
                rows.append((t, idx[start], exit_date, d - start, ret, open_trade))
            else:
                d += 1
    return pd.DataFrame(rows, columns=["asset", "entry", "exit", "days", "ret", "open"])


def metrics(ret: pd.Series, trades: pd.DataFrame | None = None, turnover: pd.Series | None = None,
            exposure: pd.Series | None = None) -> dict:
    ret = ret.dropna()
    eq = (1 + ret).cumprod()
    years = len(ret) / TRADING_DAYS
    cagr = eq.iloc[-1] ** (1 / years) - 1
    vol = ret.std() * np.sqrt(TRADING_DAYS)
    sharpe = ret.mean() / ret.std() * np.sqrt(TRADING_DAYS) if ret.std() > 0 else np.nan
    downside = ret[ret < 0].std() * np.sqrt(TRADING_DAYS)
    sortino = ret.mean() * TRADING_DAYS / downside if downside > 0 else np.nan
    dd = eq / eq.cummax() - 1
    mdd = dd.min()
    out = {
        "start": ret.index[0].date(), "end": ret.index[-1].date(), "years": round(years, 1),
        "CAGR": cagr, "vol": vol, "Sharpe": sharpe, "Sortino": sortino,
        "maxDD": mdd, "Calmar": cagr / abs(mdd) if mdd < 0 else np.nan,
        "total_x": eq.iloc[-1],
    }
    if trades is not None:
        tr = trades[(trades.entry >= ret.index[0]) & (trades.entry <= ret.index[-1])]
        out.update({
            "trades": len(tr),
            "trades_per_yr": len(tr) / years,
            "win_rate": (tr.ret > 0).mean() if len(tr) else np.nan,
            "avg_trade": tr.ret.mean() if len(tr) else np.nan,
            "avg_days": tr.days.mean() if len(tr) else np.nan,
        })
    if turnover is not None:
        out["turnover_yr"] = turnover.reindex(ret.index).sum() / years
    if exposure is not None:
        out["exposure"] = exposure.reindex(ret.index).mean()
    return out


def yearly(ret: pd.Series) -> pd.Series:
    return (1 + ret).groupby(ret.index.year).prod() - 1
