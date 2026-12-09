# Strategy backtest results (round 1: ETF timing)

> Round 2 (stock picking, small caps, factors, congressional trades) is in
> [RESULTS_ROUND2.md](RESULTS_ROUND2.md). Numbers below were re-run after cash was changed to earn
> the T-bill rate instead of 0%.

**Bottom line:** over 2004 to Dec 2026, no strategy tested beat buy-and-hold SPY after costs.
The closest were **Dual momentum** (10.2% a year vs SPY's 10.3%) and **Trend + dip-buying SPY**
(9.6%). Both had much smaller worst drawdowns (-38% and -32% vs -55%) and better Sharpe ratios.
Holding QQQ returned 15.2% a year, but picking QQQ is hindsight.

## How it was tested

* **Data:** daily OHLC for 16 ETFs, 1993–2026 (Twelve Data). ETFs avoid survivorship bias.
* **No lookahead:** signals use the close of day *t*; trades fill at the **open of day t+1**.
  A check (truncating the data and re-running) confirms no strategy's past signals change.
* **Costs:** 5 bps per side (spread + slippage; Robinhood has no commission). Also shown at 15 bps.
* **Overfitting control:** each strategy is shown three ways:
  1. **Walk-forward out-of-sample (headline):** every year from 2004, parameters are picked
     by Sharpe ratio using only data *before* that year, then traded for that year.
  2. **Fixed textbook defaults** chosen before running anything (e.g. 200-day SMA, RSI(2) < 10).
  3. **In-sample best** (picked with hindsight) in `results/summary.csv`, only to show how much
     optimisation flatters results. Don't trust those numbers.
* **Window:** 2004-01 to 2026-12-08 (23 years) so every strategy is compared on the same dates.
  SPY-only strategies are also run back to 1993 (`results/summary.csv`).

## Walk-forward out-of-sample results, 2004–2026 (5 bps costs)

| Strategy | CAGR | CAGR @15bps | Sharpe | Max DD | Trades | Win rate | Time invested | Years beating SPY |
|---|---|---|---|---|---|---|---|---|
| Buy & hold QQQ (hindsight pick) | 15.2% | 15.2% | 0.76 | -52% | 1 | – | 100% | 70% |
| **Buy & hold SPY (benchmark)** | **10.3%** | 10.3% | 0.62 | -55% | 1 | – | 100% | – |
| Dual momentum SPY/EFA/TLT | 10.2% | 9.4% | 0.69 | -38% | 79 | 68% | 100% | 43% |
| Trend + dip-buying SPY | 9.6% | 7.9% | 0.70 | -32% | 141 | 56% | 82% | 22% |
| Sector momentum → TLT when risk-off | 8.8% | 7.9% | 0.61 | -30% | 236 | 58% | 100% | 39% |
| Sector momentum (cash when risk-off) | 7.4% | 6.8% | 0.61 | -20% | 217 | 57% | 76% | 26% |
| SPY 200-day trend → cash | 6.2% | 6.0% | 0.59 | -25% | 24 | 58% | 73% | 13% |
| RSI(2) swing QQQ | 6.0% | 4.6% | 0.74 | -12% | 142 | 69% | 9% | 35% |
| Donchian breakout SPY | 5.6% | 5.2% | 0.56 | -25% | 34 | 59% | 64% | 17% |
| SPY 200-day trend → TLT | 5.2% | 4.8% | 0.41 | -43% | 50 | 54% | 100% | 17% |
| RSI(2) swing ETF basket | 4.3% | 2.5% | 0.69 | -15% | 977 | 69% | 14% | 26% |
| RSI(2) swing SPY | 3.6% | 1.8% | 0.62 | -16% | 163 | 72% | 12% | 22% |

Sub-periods (walk-forward CAGR):

| | 2004–2014 | 2015–2026 |
|---|---|---|
| SPY | 7.5% | 12.9% |
| Trend + dip-buying SPY | 7.2% | 11.8% |
| Dual momentum | 14.1% | 6.6% |
| Sector momentum → TLT | 9.5% | 8.0% |

Note: the first version of this file (cash earning 0%) showed Trend + dip-buying at 10.5%.
Giving cash a T-bill yield changed which settings the walk-forward picked, and the result fell to 9.6%.
That sensitivity is itself a warning sign: the edge is not robust.

## What the strategies do

* **Trend + dip-buying SPY:** hold SPY while it's above its 200-day average. Below it, sit in
  cash except for short bounce trades when RSI(2) drops under 5–20 (exit when price closes above
  its 5-day average).
* **Dual momentum:** each month hold whichever of SPY or EFA (international) has the better
  trailing return; if neither is positive, hold TLT (long Treasuries).
* **Sector momentum:** each month hold the top 1–4 of the 9 sector SPDRs by 3–12 month return;
  go to cash or TLT when SPY is below its 200-day average.
* **RSI(2) swing:** classic short-term pullback trade: buy when 2-day RSI is deeply oversold,
  sell a few days later on a bounce. High win rate (68–75%) but tiny average gain, mostly in
  cash, and costs eat most of it.
* **200-day trend, Donchian breakout:** classic trend-following on SPY.

## What this means for the bot

1. **High win rate ≠ profit.** RSI(2) swing trades won 70–75% of the time and still earned
   2–6% a year, because the money sits idle 85–90% of the time.
2. **Trend filters mainly cut drawdowns, not boost returns.** Every timing strategy cut the
   worst loss from -55% to roughly -20% to -38%, but most gave up return in the 2010s–2020s bull market.
3. **Costs matter.** Going from 5 to 15 bps per side knocks ~2 points a year off the dip-buying
   strategy. Fills near the open with limit orders would be important.
4. The growth-tilt idea (trend + dip-buying on QQQ) was tested in round 2; see RESULTS_ROUND2.md.

## Limitations (read these)

* **Dividends are approximated**: Twelve Data's free plan has no dividend history, so every
  equity ETF accrues the S&P 500's dividend yield and TLT accrues the 10-year Treasury yield.
  Sector ETFs with higher or lower yields than the S&P are slightly mis-stated.
* **Cash earns 0%.** Strategies that sit in cash would have earned T-bill interest (T-bills averaged
  very roughly 1.5% over 2004–2026: about +0.3 points a year for the trend strategies, up to
  about +1.4 points for the RSI(2) swing strategies that are mostly in cash; still well below SPY). Sharpe ratios also use a 0% risk-free rate.
* Weights are assumed to stay at target between rebalances (small drift error for multi-ETF strategies).
* Taxes are ignored. Short-term swing trading in a taxable account would lose a big chunk of
  gains to short-term capital gains tax compared with buy-and-hold.
* 23 years with only a handful of bear markets (2008, 2020, 2022) is still a small sample.
* Dual momentum's 2004–2005 picks had less than 3 years of training data, so they used the
  first grid value (3-month lookback).

Files: `results/summary.csv` (all metrics, all modes), `results/yearly_oos.csv` (year-by-year
returns), `results/wf_choices.csv` (parameters chosen each year), `results/years_beating_spy.csv`.
