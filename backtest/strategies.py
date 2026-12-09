"""Strategy signal functions.

Every function takes the price panel (see data.load_panel) plus parameters and returns
a DataFrame of TARGET weights decided at each day's close, using only data up to and
including that close. The engine fills them at the next day's open.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import SECTORS


def _empty(panel):
    return pd.DataFrame(0.0, index=panel["close"].index, columns=panel["close"].columns)


def _month_end_mask(index: pd.DatetimeIndex) -> pd.Series:
    s = pd.Series(index, index=index)
    return s.groupby([index.year, index.month]).transform("max") == s


def rsi(close: pd.Series, n: int) -> pd.Series:
    """Wilder RSI."""
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn
    return 100 - 100 / (1 + rs)


# ---------------------------------------------------------------- 1. benchmark
def buy_hold(panel, ticker="SPY"):
    W = _empty(panel)
    W[ticker] = panel["close"][ticker].notna().astype(float)
    return W


# ---------------------------------------------------------------- 2. trend filter
def sma_trend(panel, ticker="SPY", n=200, alt=None, band=0.0):
    """Long `ticker` while close > SMA(n)*(1+band); exit below SMA(n)*(1-band).
    When out, hold `alt` (e.g. 'TLT') if given and available, else cash."""
    c = panel["close"][ticker]
    sma = c.rolling(n).mean()
    state = pd.Series(np.nan, index=c.index)
    state[c > sma * (1 + band)] = 1.0
    state[c < sma * (1 - band)] = 0.0
    state = state.ffill().fillna(0.0).where(sma.notna(), 0.0)
    W = _empty(panel)
    W[ticker] = state
    if alt:
        W[alt] = (1 - state) * panel["close"][alt].notna()
    return W


# ---------------------------------------------------------------- 3. RSI(2) mean reversion (swing)
def rsi2_swing(panel, ticker="SPY", entry=10, exit_rule="sma5", trend=True, max_hold=10):
    """Connors-style pullback: buy when RSI(2) < entry (and close > SMA200 if trend),
    sell when close > SMA(5) (or RSI(2) > 70), or after `max_hold` days."""
    c = panel["close"][ticker]
    r = rsi(c, 2)
    sma200 = c.rolling(200).mean()
    sma5 = c.rolling(5).mean()
    buy = (r < entry) & ((c > sma200) if trend else True) & sma200.notna()
    if exit_rule == "sma5":
        sell = c > sma5
    else:
        sell = r > 70
    pos = np.zeros(len(c))
    held, age = False, 0
    b, s = buy.values, sell.values
    for i in range(len(c)):
        if held:
            age += 1
            if s[i] or age >= max_hold:
                held = False
        elif b[i]:
            held, age = True, 0
        pos[i] = 1.0 if held else 0.0
    W = _empty(panel)
    W[ticker] = pos
    return W


def rsi2_basket(panel, universe=("SPY", "QQQ", "IWM", *SECTORS), entry=10, exit_rule="sma5",
                slots=3, max_hold=10):
    """RSI(2) pullback across a basket of ETFs. Up to `slots` positions, each 1/slots of capital."""
    sig = pd.DataFrame({t: rsi2_swing(panel, t, entry, exit_rule, True, max_hold)[t] for t in universe})
    # Priority: keep existing positions, add new ones by lowest RSI until slots are full.
    rs = pd.DataFrame({t: rsi(panel["close"][t], 2) for t in universe})
    out = np.zeros(sig.shape)
    S, R = sig.values, rs.values
    for i in range(len(sig)):
        prev = out[i - 1] > 0 if i else np.zeros(sig.shape[1], bool)
        keep = prev & (S[i] > 0)
        new = (S[i] > 0) & ~prev
        free = slots - keep.sum()
        chosen = keep.copy()
        if free > 0 and new.any():
            cand = np.where(new)[0]
            cand = cand[np.argsort(R[i, cand])][:free]
            chosen[cand] = True
        out[i, chosen] = 1.0 / slots
    W = _empty(panel)
    W[list(universe)] = out
    return W


# ---------------------------------------------------------------- 4. sector momentum rotation
def sector_momentum(panel, lookback=6, top=3, trend_filter=True, alt=None, universe=tuple(SECTORS)):
    """Monthly: hold the `top` sector ETFs by trailing `lookback`-month return.
    If trend_filter and SPY < SMA200 at month end, hold `alt` (or cash) instead."""
    c = panel["close"][list(universe)]
    mom = c / c.shift(21 * lookback) - 1
    spy = panel["close"]["SPY"]
    risk_on = spy > spy.rolling(200).mean()
    me = _month_end_mask(c.index)
    W = _empty(panel)
    rows = W.copy() * np.nan
    for d in c.index[me.values]:
        m = mom.loc[d].dropna()
        if len(m) < top:
            continue
        rows.loc[d] = 0.0
        if trend_filter and not risk_on.loc[d]:
            if alt and pd.notna(panel["close"].loc[d, alt]):
                rows.loc[d, alt] = 1.0
            continue
        rows.loc[d, m.nlargest(top).index] = 1.0 / top
    return rows.ffill().fillna(0.0)


# ---------------------------------------------------------------- 5. dual momentum
def dual_momentum(panel, lookback=12, risky=("SPY", "EFA"), safe="TLT"):
    """Antonacci-style: monthly, if best risky asset's trailing return > 0 hold it, else `safe`."""
    c = panel["close"]
    me = _month_end_mask(c.index)
    rows = _empty(panel) * np.nan
    mom = c / c.shift(21 * lookback) - 1
    for d in c.index[me.values]:
        m = mom.loc[d, list(risky)]
        if m.isna().any() or pd.isna(c.loc[d, safe]):
            continue
        rows.loc[d] = 0.0
        best = m.idxmax()
        rows.loc[d, best if m[best] > 0 else safe] = 1.0
    return rows.ffill().fillna(0.0)


# ---------------------------------------------------------------- 6. breakout (Donchian)
def donchian(panel, ticker="SPY", entry=50, exit=20):
    c, h, l = panel["close"][ticker], panel["high"][ticker], panel["low"][ticker]
    hi = h.rolling(entry).max().shift(1)
    lo = l.rolling(exit).min().shift(1)
    state = pd.Series(np.nan, index=c.index)
    state[c > hi] = 1.0
    state[c < lo] = 0.0
    W = _empty(panel)
    W[ticker] = state.ffill().fillna(0.0)
    return W


# ---------------------------------------------------------------- 7. trend + dip combo
def trend_plus_dips(panel, ticker="SPY", n=200, entry=10):
    """Hold `ticker` when above SMA(n); when below, only take RSI(2) < entry bounces (exit > SMA5)."""
    trend = sma_trend(panel, ticker, n)[ticker]
    c = panel["close"][ticker]
    r = rsi(c, 2)
    sma5 = c.rolling(5).mean()
    pos = trend.values.copy()
    held = False
    for i in range(len(c)):
        if trend.iloc[i] > 0:
            held = False
            continue
        if held and (c.iloc[i] > sma5.iloc[i]):
            held = False
        elif not held and r.iloc[i] < entry:
            held = True
        pos[i] = 1.0 if held else 0.0
    W = _empty(panel)
    W[ticker] = pos
    return W
