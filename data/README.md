# Data

* `prices/*.csv` — daily OHLCV for 16 ETFs (SPY from Feb 1993, sector SPDRs from Dec 1998,
  QQQ 1999, IWM 2000, EFA 2001, TLT/SHY 2002, GLD 2004) through 2026-12-08, pulled from
  Twelve Data. Prices are split-adjusted but **not** dividend-adjusted.
* `macro/shiller_sp500_monthly.csv` — Robert Shiller's monthly S&P 500 dataset (via
  github.com/datasets/s-and-p-500): dividends and 10-year Treasury yield. Used to approximate
  dividends/coupons because Twelve Data's free plan does not expose dividend history.

Index ETFs are used instead of individual stocks on purpose: they have no survivorship bias
(you could have bought every one of them on the dates shown).

Round 2 additions:

* `prices/` also holds factor ETFs (IJR, IWC, IWN, IWO, VBR, MDY, RSP, VTV, VUG, IWD, IWF, SPHQ,
  QUAL, MTUM, VLUE, USMV, SPLV) from Twelve Data.
* `stocks/*.csv` — daily prices for 71 individual stocks, 2013–2026 (Twelve Data). Chosen as the
  Senate's most-bought names plus a random sample of current S&P 500 members (`_universe_plan.csv`).
  Delisted names (FireEye, Celgene, Whole Foods, ...) are missing: survivorship bias.
* `macro/ff5_mom_monthly.csv` — Fama-French 5 factors + momentum + T-bill rate, 1963–2026
  (Ken French data library, via github.com/haribharadwaj/FamaFrench).
* `congress_senate_2012_2020.json` — Senate Stock Watcher dataset (github.com/timothycarambat/senate-stock-watcher-data).
* `congress_2026_capitolstockwatch.csv` — 2026 House + Senate trades with filing dates
  (github.com/MichaelBMiner/capitol-stock-watch-open-data, CC BY 4.0).
