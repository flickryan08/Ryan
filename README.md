# Trading bot research

Backtests of swing-trading / investing strategies on US ETFs, compared to buy-and-hold SPY.
The end goal is a bot that trades through Robinhood; this repo is the research step.

```
pip install -r requirements.txt
python -m backtest.run_all        # ~1 minute, writes results/
```

* `backtest/data.py` — loads prices, approximates dividends
* `backtest/engine.py` — daily backtester (signal at close, fill at next open, costs per side)
* `backtest/strategies.py` — the strategies
* `backtest/walkforward.py` — anchored walk-forward parameter selection
* `backtest/run_all.py` — runs everything
* `RESULTS.md` — findings
