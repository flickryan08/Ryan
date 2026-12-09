"""Load daily OHLC prices and build approximate total-return inputs.

Data sources (see data/README.md):
  * data/prices/*.csv  - daily OHLCV from Twelve Data (split-adjusted, NOT dividend-adjusted)
  * data/macro/shiller_sp500_monthly.csv - Shiller S&P 500 monthly dividends + 10y yield

Twelve Data's free plan does not expose dividends, so distributions are approximated:
  * Equity ETFs accrue the S&P 500 trailing dividend yield (D/P) every trading day.
  * TLT accrues the 10-year Treasury yield every trading day (TLT's own yield is
    usually a bit higher, so this is slightly conservative).
  * GLD and SHY accrue nothing extra (SHY's price-only return understates it slightly).
  * Uninvested cash earns the 1-month T-bill rate (Fama-French RF series).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PRICE_DIR = ROOT / "data" / "prices"
STOCK_DIR = ROOT / "data" / "stocks"
FF = ROOT / "data" / "macro" / "ff5_mom_monthly.csv"
SHILLER = ROOT / "data" / "macro" / "shiller_sp500_monthly.csv"

EQUITY = {"SPY", "QQQ", "IWM", "EFA", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"}
SECTORS = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
TRADING_DAYS = 252


def load_ohlc(tickers) -> dict[str, pd.DataFrame]:
    out = {}
    for t in tickers:
        f = PRICE_DIR / f"{t}.csv"
        if not f.exists():
            f = STOCK_DIR / f"{t}.csv"
        d = pd.read_csv(f, parse_dates=["date"]).set_index("date").sort_index()
        out[t] = d[["open", "high", "low", "close", "volume"]].astype(float)
    return out


def _macro_daily(index: pd.DatetimeIndex) -> pd.DataFrame:
    m = pd.read_csv(SHILLER, parse_dates=["Date"]).set_index("Date")
    m["dy"] = m["Dividend"] / m["SP500"]  # annual dividend yield
    m["y10"] = m["Long Interest Rate"] / 100.0
    m = m[["dy", "y10"]].ffill()
    ff = pd.read_csv(FF, parse_dates=["date"]).set_index("date")
    # FF RF is the 1-month T-bill return for that month (known at the start of the month).
    rf = (ff["RF"] / 100.0).rename("rf_m")
    rf.index = rf.index.to_period("M").to_timestamp()  # first of the month it applies to
    m = m.join(rf, how="outer").ffill()
    # Monthly rows are dated the 1st; use them only from the following month
    # (avoids any lookahead when the yield is used as a signal input).
    m.index = m.index + pd.offsets.MonthBegin(1)
    out = m.reindex(index.union(m.index)).ffill().reindex(index)
    return out


def load_panel(tickers) -> dict[str, pd.DataFrame]:
    """Wide DataFrames (date x ticker): open, close, high, low, carry.

    carry = per-day income accrual (fraction) added to the close-to-close return.
    """
    raw = load_ohlc(tickers)
    idx = pd.DatetimeIndex(sorted(set().union(*[d.index for d in raw.values()])))
    panel = {f: pd.DataFrame({t: raw[t][f] for t in tickers}).reindex(idx) for f in ("open", "high", "low", "close")}
    macro = _macro_daily(idx)
    carry = pd.DataFrame(0.0, index=idx, columns=list(tickers))
    for t in tickers:
        if t in EQUITY:
            carry[t] = macro["dy"] / TRADING_DAYS
        elif t == "TLT":
            carry[t] = macro["y10"] / TRADING_DAYS
    carry = carry.where(panel["close"].notna(), np.nan)
    panel["carry"] = carry
    # daily T-bill return earned on uninvested cash (approx: monthly RF spread over ~21 days)
    panel["cash"] = (macro["rf_m"] / 21.0).fillna(0.0)
    return panel
