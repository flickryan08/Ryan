# Trading bot research

Backtests of swing-trading / investing strategies on US ETFs, compared to buy-and-hold SPY.
The end goal is a bot that trades through Robinhood; this repo is the research step.

```
pip install -r requirements.txt
python -m backtest.run_all        # round 1, ~1 minute, writes results/
python -m backtest.round2         # round 2
python -m backtest.round2_checks  # round 2 robustness checks
```

* `backtest/data.py` — loads prices, approximates dividends
* `backtest/engine.py` — daily backtester (signal at close, fill at next open, costs per side)
* `backtest/strategies.py` — the strategies
* `backtest/walkforward.py` — anchored walk-forward parameter selection
* `backtest/run_all.py` — runs everything
* `backtest/round2.py`, `backtest/round2_checks.py` — factors, small caps, stock picking, congress trades
* `RESULTS.md` — round 1 findings (ETF timing)
* `RESULTS_ROUND2.md` — round 2 findings
