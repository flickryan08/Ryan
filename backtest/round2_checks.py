"""Robustness checks for the round-2 strategies that looked best. python -m backtest.round2_checks"""
import pandas as pd, numpy as np
from . import engine, strategies as S
from .data import load_panel
from .walkforward import walk_forward
from . import round2 as R

def run_wf(panel, f, grid, start, cost, mty=3):
    res, ch, _ = walk_forward(panel, f, grid, oos_start=int(start[:4]), cost_bps=cost, min_train_years=mty)
    return res, ch

def main():
    rows = []
    # (a) trend + dip rule across indexes, 2007-2026
    p = load_panel(["SPY", "QQQ", "IWM", "EFA", "MDY", "XLK"])
    for t in ["QQQ", "SPY", "IWM", "EFA", "MDY", "XLK"]:
        g = [{"ticker": t, "n": n, "entry": e} for n in (150, 200) for e in (5, 10, 20)]
        for cost in (5, 15):
            res, ch = run_wf(p, S.trend_plus_dips, g, "2007", cost)
            bh = engine.run(p, S.buy_hold(p, t), cost).returns
            for a, b in [("2007-01-01", "2026-12-31"), ("2007-01-01", "2016-12-31"), ("2017-01-01", "2026-12-31")]:
                m = R.summarize(f"trend+dips {t}", res.returns, start=a, end=b)
                mb = R.summarize(f"B&H {t}", bh, start=a, end=b)
                rows.append(dict(test="trend+dips", asset=t, cost_bps=cost, period=f"{a[:4]}-{b[:4]}",
                                 CAGR=m["CAGR"], BH_CAGR=mb["CAGR"], maxDD=m["maxDD"], BH_maxDD=mb["maxDD"],
                                 Sharpe=m["Sharpe"], BH_Sharpe=mb["Sharpe"]))
            if t == "QQQ" and cost == 5:
                print("QQQ walk-forward choices:\n", ch.tail(8).to_string(index=False))
    df = pd.DataFrame(rows)
    print(df.to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    df.to_csv(R.OUT / "round2_check_trend_dips.csv", index=False, float_format="%.4f")

    # (b) stock signals: sub-universes, higher cost, drop the 3 biggest winners
    uni = R.stock_universe()
    plan = pd.read_csv(R.STOCK_DIR / "_universe_plan.csv")
    rand = [t for t in plan[plan.group == "random_sp500"].ticker if t in uni]
    sen = [t for t in uni if t not in rand]
    panel = load_panel(["SPY", *uni])
    panel["volume"] = pd.DataFrame({t: pd.read_csv(R.STOCK_DIR / f"{t}.csv", parse_dates=["date"]).set_index("date")["volume"] for t in uni}).reindex(panel["close"].index)
    c = panel["close"][uni]
    tot = (c.ffill().iloc[-1] / c.loc["2016-01-04":].bfill().iloc[0])
    top3 = list(tot.nlargest(3).index)
    print("biggest winners 2016-2026:", tot.nlargest(5).round(1).to_dict())
    out = []
    for label, U in [("all 71", uni), ("senate-picked names", sen), ("random S&P 500 names", rand), (f"all minus {top3}", [t for t in uni if t not in top3])]:
        ewW = R.equal_weight(panel, U)
        if len(U) < 25:
            # xs_rank needs >=20 names; relax for the small random group
            pass
        for cost in (10, 25):
            ew = engine.run(panel, R.xs_rank_portfolio(panel, U, c[U] * 0 + 1, 1.0, min_names=10), cost).returns
            mom = engine.run(panel, R.xs_rank_portfolio(panel, U, R.momentum_score(panel, U, 12, 1), 0.2, min_names=10), cost)
            gap = engine.run(panel, R.earnings_gap(panel, U, 0.05, 2.0, 40, 1), cost)
            W = R.earnings_gap(panel, U, 0.05, 2.0, 40, 1)
            npos = (W > 0).sum(axis=1)[W.index >= "2016-01-01"]
            for name, r in [("EW", ew), ("momentum 12-1 top20%", mom.returns), ("gap-up drift 5%/2x/40d", gap.returns)]:
                m = R.summarize(name, r, start="2016-01-01")
                out.append(dict(universe=label, n=len(U), cost_bps=cost, strategy=name, CAGR=m["CAGR"], Sharpe=m["Sharpe"], maxDD=m["maxDD"],
                                avg_positions=npos.mean() if name.startswith("gap") else np.nan))
    df2 = pd.DataFrame(out)
    print(df2.to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    df2.to_csv(R.OUT / "round2_check_stock_signals.csv", index=False, float_format="%.4f")

if __name__ == "__main__":
    main()
