# Data

* `prices/*.csv` — daily OHLCV for 16 ETFs (SPY from Feb 1993, sector SPDRs from Dec 1998,
  QQQ 1999, IWM 2000, EFA 2001, TLT/SHY 2002, GLD 2004) through 2026-12-08, pulled from
  Twelve Data. Prices are split-adjusted but **not** dividend-adjusted.
* `macro/shiller_sp500_monthly.csv` — Robert Shiller's monthly S&P 500 dataset (via
  github.com/datasets/s-and-p-500): dividends and 10-year Treasury yield. Used to approximate
  dividends/coupons because Twelve Data's free plan does not expose dividend history.

Index ETFs are used instead of individual stocks on purpose: they have no survivorship bias
(you could have bought every one of them on the dates shown).
