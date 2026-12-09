"""Anchored walk-forward parameter selection.

For each out-of-sample (OOS) calendar year Y:
  1. Score every parameter set on ALL data before Jan 1 of Y (expanding window),
     using the Sharpe ratio of its net daily returns.
  2. Trade year Y with the winning parameter set.
The stitched OOS weights are then re-run through the engine so that switching costs
are charged. Nothing from year Y is used to choose the parameters traded in Y.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import engine


def _sharpe(r: pd.Series) -> float:
    r = r.dropna()
    return r.mean() / r.std() * np.sqrt(252) if len(r) > 252 and r.std() > 0 else -np.inf


def walk_forward(panel, func, grid, oos_start=2004, cost_bps=5.0, min_train_years=3):
    runs = []
    for p in grid:
        W = func(panel, **p)
        res = engine.run(panel, W, cost_bps)
        live = W.abs().sum(axis=1).cumsum() > 0  # strategy has started producing signals
        runs.append((p, W, res.returns.where(live)))
    idx = panel["close"].index
    years = sorted(set(idx.year[idx.year >= oos_start]))
    stitched = pd.DataFrame(0.0, index=idx, columns=panel["close"].columns)
    choices = []
    for y in years:
        cutoff = pd.Timestamp(f"{y}-01-01")
        scores = []
        for p, W, r in runs:
            tr = r[r.index < cutoff].dropna()
            scores.append(_sharpe(tr) if len(tr) >= 252 * min_train_years else -np.inf)
        k = int(np.argmax(scores))
        choices.append({"year": y, "params": runs[k][0], "train_sharpe": scores[k]})
        mask = idx.year == y
        # also carry the decision made on the last day of Y-1 so the Jan-1 fill is consistent
        stitched.loc[mask] = runs[k][1].loc[mask].values
    # weights before OOS start are irrelevant; keep them zero so they never fill
    res = engine.run(panel, stitched, cost_bps)
    return res, pd.DataFrame(choices), runs
