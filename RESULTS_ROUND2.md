# Round 2: stock picking, small caps, factors and congressional trades

**Bottom line:** none of the round-2 ideas showed a reliable edge over the S&P 500 once trading
costs, lookahead and hindsight were handled. Each result that first looked like a win came from
something that couldn't have been known in advance:

* Stock momentum and "earnings gap" strategies beat the market only because of NVDA, MU and TSLA.
* Copying senators' trades did worse than SPY.
* Small caps and value stocks trailed SPY for 20+ years.
* Trend + dip-buying on QQQ worked only on tech-heavy indexes and only at very low trading costs.

The most useful finding for the bot is about risk, not return. A trend filter on a growth index
kept roughly the same return as buy-and-hold with **about half the worst drawdown** (-24% vs -52% on QQQ).

Run it: `python -m backtest.round2` and `python -m backtest.round2_checks`. Raw tables are in `results/round2_*.csv`.

## What data was available

| Idea | Data used | Limitation |
|---|---|---|
| Insider buying (Form 4) | **Could not test** | Quiver has no active subscription, Twelve Data's insider endpoint needs its Pro plan, and SEC/openinsider are blocked from this environment |
| Congress trades | Senate Stock Watcher (8,350 Senate trades 2012–2020) + CapitolStockWatch (2026 House+Senate filings), both free on GitHub | Senate file has no filing date, so trades are assumed public 45 days after the trade (the legal deadline). Prices only for 71 stocks, covering 44% of the buys |
| Small cap / value / growth / quality / momentum / low-vol | 19 ETFs (IJR, IWC, IWN, IWO, VBR, MDY, RSP, VTV, VUG, IWD, IWF, SPHQ, QUAL, MTUM, VLUE, USMV, SPLV, QQQ, IWM), 1995–2026 | Real, tradable funds with no survivorship bias, but the factor-tilted ones only start in 2013 |
| Factor premia, long history | Fama-French 5 factors + momentum, monthly 1963–2026 | Long-short paper portfolios before costs; you can't short cheaply on Robinhood |
| Stock-level signals | 71 stocks, daily 2013–2026 (Twelve Data free plan: 8 calls a minute) | **Survivorship bias**: today's stocks only. Each result is therefore compared with an equal-weight portfolio of the *same* 71 stocks, so the bias hits both sides |

## A. 60 years of factor premia (Fama-French, long-short, before costs)

| Factor | 1963–1999 | 2000–2026 | 2010–2026 |
|---|---|---|---|
| Market minus T-bills | 5.9% | 6.4% | 12.6% |
| Small minus big (**size**) | 1.8% | 1.4% | **-1.5%** |
| Cheap minus expensive (**value**) | 3.9% | 1.9% | **-1.3%** |
| Profitable minus unprofitable (**quality**) | 1.9% | 3.7% | 1.4% |
| Conservative minus aggressive investment | 2.9% | 2.4% | 0.1% |
| Winners minus losers (**momentum**) | 10.5% | 0.8% | 2.6% |

The textbook "small caps and cheap stocks beat the market" premiums have shrunk to nothing or
turned negative since 2010. Momentum was huge before 2000 and small since. Quality has held up best.

## B. Tradable factor ETFs and ETF strategies

Buy-and-hold vs SPY over each fund's own life (5 bps costs):

| ETF | Since | CAGR | SPY same period | Difference | Max DD |
|---|---|---|---|---|---|
| QQQ Nasdaq 100 | 1999 | 11.4% | 8.1% | **+3.3** | -82% |
| IWM Russell 2000 | 2000 | 8.5% | 8.1% | +0.4 | -58% |
| IJR S&P 600 small cap | 2000 | 8.3% | 8.1% | +0.3 | -59% |
| VUG Large growth | 2004 | 10.4% | 10.3% | +0.2 | -51% |
| MTUM Momentum | 2013 | 12.5% | 13.4% | -0.9 | -34% |
| MDY Mid cap | 1995 | 9.5% | 10.5% | -1.0 | -56% |
| IWN Small-cap value | 2000 | 7.0% | 8.1% | -1.1 | -63% |
| RSP Equal-weight S&P | 2003 | 9.4% | 10.9% | -1.5 | -61% |
| QUAL Quality | 2013 | 11.6% | 13.4% | -1.9 | -34% |
| VBR Small-cap value | 2004 | 7.2% | 10.3% | -3.0 | -64% |
| VTV Large value | 2004 | 6.9% | 10.3% | -3.4 | -61% |
| VLUE Value | 2013 | 9.4% | 13.5% | -4.1 | -40% |
| USMV Min volatility | 2013 | 8.7% | 13.5% | -4.7 | -33% |
| IWC Micro cap | 2005 | 5.7% | 10.5% | **-4.8** | -65% |

Strategies, walk-forward out-of-sample 2007–2026 (settings re-picked each year using only past data):

| Strategy | CAGR | Sharpe | Max DD | Years beating SPY |
|---|---|---|---|---|
| **QQQ trend + dip-buying** | **17.3%** | **1.02** | **-24%** | 60% |
| Buy & hold QQQ | 16.4% | 0.79 | -52% | 75% |
| 50% QQQ / 50% small-cap value | 10.8% | 0.58 | -55% | 45% |
| QQQ 200-day trend filter | 10.3% | 0.74 | -26% | 35% |
| **Buy & hold SPY** | **10.3%** | 0.60 | -55% | – |
| Equal-weight S&P (RSP) | 7.9% | 0.47 | -61% | 35% |
| Factor-ETF momentum rotation (13 ETFs) | 6.9% | 0.51 | -26% | 35% |
| Small-cap value buy & hold | 4.8% | 0.31 | -63% | 35% |
| Small-cap value + 200-day trend filter | -1.9% | -0.05 | -54% | 15% |

**Robustness check on "trend + dip-buying"** (the same rule applied to other indexes, 2007–2026):

| Index | Rule @5 bps | Rule @15 bps | Buy & hold | Rule max DD | B&H max DD |
|---|---|---|---|---|---|
| QQQ | 17.3% | 15.8% | 16.4% | -24% | -52% |
| XLK (tech) | 16.4% | 15.4% | 15.9% | -27% | -52% |
| SPY | 10.3% | 8.4% | 10.3% | -32% | -55% |
| MDY (mid cap) | 6.7% | 4.5% | 7.8% | -45% | -56% |
| IWM (small cap) | 5.4% | 3.5% | 8.1% | -49% | -58% |
| EFA (international) | 3.1% | 1.3% | 3.4% | -36% | -62% |

It only added return on tech, and at 15 bps per side even that disappears. Its reliable effect is
cutting the worst drawdown roughly in half.

## C. Stock picking (71 stocks, walk-forward 2016–2026, 10 bps per side)

| Strategy | CAGR | Sharpe | Max DD | Trades | Win rate |
|---|---|---|---|---|---|
| Earnings-gap-up drift (buy after a ≥3–8% gap on heavy volume, hold 20–60 days) | 23.9% | 0.88 | -58% | 239 | 62% |
| Momentum: top 20% by 12-month return | 23.0% | 0.87 | -50% | 331 | 55% |
| Momentum + SPY trend filter | 17.6% | 0.84 | -34% | 499 | 48% |
| **Equal-weight all 71 stocks (benchmark)** | **15.4%** | 0.89 | -36% | – | – |
| Buy & hold SPY | 14.2% | 0.83 | -34% | – | – |
| Low volatility (calmest 20%) | 8.5% | 0.66 | -27% | 438 | 54% |
| Short-term reversal (buy last week's losers) | 7.0% | 0.40 | -54% | 4,416 | 56% |
| Earnings-gap-down bounce | -1.5% | 0.11 | -62% | 240 | 50% |

**Why I don't trust the two winners:** NVDA rose 160x in this window, MU 46x, TSLA 25x.

* Remove just those three and momentum earns 14.6% vs 13.6% for equal weight. Gap-up drift drops to
  14.5% at 10 bps and 10.3% at 25 bps.
* On the 13 randomly chosen S&P 500 names, gap-up drift made 5.4% vs 19.0% for equal weight.
* The 71 stocks are names that survived to 2026, which flatters any "buy what's going up" rule.

## D. Copying senators' stock purchases (2014–2021)

2,672 Senate purchases. Each is bought when it would have become public, held for a fixed period,
with all open positions weighted equally (10 bps).

| Strategy | CAGR | Sharpe | Max DD | Win rate |
|---|---|---|---|---|
| Copy buys, hold 1 month | 6.3% | 0.41 | -45% | 55% |
| Copy buys, hold 3 months | 8.6% | 0.51 | -42% | 62% |
| Copy buys, hold 6 months | 12.3% | 0.71 | -35% | 68% |
| Copy buys, hold 12 months | 12.8% | 0.75 | -34% | 76% |
| Buy & hold SPY | 13.4% | 0.81 | -34% | – |
| Equal-weight the same stocks | 15.3% | 0.86 | -36% | – |

Event study: the median copied buy matched SPY almost exactly at every horizon, and only 47–51%
of them beat SPY. The 12-month *mean* is +7.8%, but that comes from a handful of big winners
the median trade didn't share. Buying on the trade date itself (impossible, since you only learn
about it weeks later) did no better, so the delay isn't what's costing returns. In 2026 House+Senate
filings, copying buys made about 10.7% annualized vs 10.8% for equal weight of the same stocks
(only 15% of the 2026 buys were in the price data, so this is a weak check).

## What this means for the bot

1. **Stock picking with free data mostly finds hindsight.** Any test on today's stocks is rigged in
   favor of momentum-style rules. A real test needs point-in-time constituents, including delisted
   stocks (e.g. Norgate, Sharadar or CRSP data).
2. **Small cap and value tilts have not paid for 20+ years.** Don't build the bot around them.
3. **Congressional trades: no evidence of an edge** after the disclosure delay, consistent with
   the academic studies.
4. **What actually helps:** stay invested in a broad or growth index and use a slow trend filter
   to avoid the worst of crashes. That gives market-like returns with much smaller drawdowns, and
   the lower drawdown is what would make modest leverage survivable. That is the only realistic
   path to "beating the market" that this data supports, and leverage needs its own careful test.
5. **To test insider buying properly**, one of these is needed:
   * an active Quiver Quant API plan (the connector is already set up),
   * the Twelve Data Pro plan, or
   * network access for this environment to `sec.gov` (free bulk Form 4 data).
