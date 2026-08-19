"""
Step 1: a simple moving-average crossover strategy (SMA cross).

EURUSD minute data is resampled to H1 (a minute strategy does not survive the
spread). Position: long when SMA(fast) > SMA(slow), short otherwise. The signal
is computed on a closed bar and the position is held through the next one, so
there is no look-ahead bias. Cost: the spread is paid on every position change.

Usage:
    python backtest_ma.py            # grid search over fast/slow
    python backtest_ma.py 24 120     # a single run plus the equity curve
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data" / "eurusd_m1.csv.gz"
RESULTS = Path(__file__).resolve().parent.parent / "results"

SPREAD = 0.00010  # 1.0 pip EURUSD, the cost of a full position flip (exit + entry)


def load_h1() -> pd.DataFrame:
    m1 = pd.read_csv(DATA, parse_dates=["time"], index_col="time")
    h1 = m1.resample("1h").agg(
        open=("open", "first"),
        high=("high", "max"),
        low=("low", "min"),
        close=("close", "last"),
        volume=("volume", "sum"),
    ).dropna()
    return h1


def backtest(h1: pd.DataFrame, fast: int, slow: int) -> pd.DataFrame:
    df = h1.copy()
    df["sma_f"] = df["close"].rolling(fast).mean()
    df["sma_s"] = df["close"].rolling(slow).mean()
    # signal on the closed bar t, position held through bar t+1
    df["signal"] = np.where(df["sma_f"] > df["sma_s"], 1.0, -1.0)
    df.loc[df["sma_s"].isna(), "signal"] = 0.0
    df["position"] = df["signal"].shift(1).fillna(0.0)

    df["ret"] = df["close"].diff().fillna(0.0)          # price change within bar t
    df["gross"] = df["position"] * df["ret"]
    df["cost"] = np.abs(df["position"].diff().fillna(0.0)) * (SPREAD / 2.0)
    df["pnl"] = df["gross"] - df["cost"]                # w jednostkach ceny (na 1 lot: *100k USD)
    df["equity"] = df["pnl"].cumsum()
    return df


def stats(df: pd.DataFrame) -> dict:
    pnl = df["pnl"]
    ann = np.sqrt(24 * 260)  # H1 bars in a year
    sharpe = pnl.mean() / pnl.std() * ann if pnl.std() > 0 else 0.0
    eq = df["equity"]
    dd = (eq - eq.cummax()).min()
    trades = int((df["position"].diff().abs() > 0).sum())
    return {
        "total_pips": eq.iloc[-1] / 0.0001,
        "sharpe": sharpe,
        "max_dd_pips": dd / 0.0001,
        "trades": trades,
    }


def main() -> None:
    h1 = load_h1()
    print(f"H1: {len(h1)} bars, {h1.index.min()} .. {h1.index.max()}")

    if len(sys.argv) == 3:
        fast, slow = int(sys.argv[1]), int(sys.argv[2])
        df = backtest(h1, fast, slow)
        s = stats(df)
        print(f"SMA({fast},{slow}): {s['total_pips']:+.0f} pips, "
              f"Sharpe {s['sharpe']:.2f}, maxDD {s['max_dd_pips']:.0f} pips, "
              f"{s['trades']} position flips")
        RESULTS.mkdir(exist_ok=True)
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(figsize=(11, 4.5))
            (df["equity"] / 0.0001).plot(ax=ax, lw=0.9)
            ax.set_title(f"EURUSD H1 — SMA({fast},{slow}) cross, spread {SPREAD/0.0001:.1f} pip")
            ax.set_ylabel("PnL [pips]")
            ax.grid(alpha=0.3)
            fig.tight_layout()
            fig.savefig(RESULTS / f"equity_sma_{fast}_{slow}.png", dpi=130)
            print(f"Chart: results/equity_sma_{fast}_{slow}.png")
        except ImportError:
            pass
        return

    rows = []
    for fast in (8, 12, 16, 24, 36, 48):
        for slow in (48, 72, 96, 120, 168, 240):
            if slow <= fast * 2:
                continue
            s = stats(backtest(h1, fast, slow))
            rows.append({"fast": fast, "slow": slow, **s})
    grid = pd.DataFrame(rows).sort_values("sharpe", ascending=False)
    print(grid.to_string(index=False, float_format=lambda v: f"{v:.2f}"))
    grid.to_csv(RESULTS / "grid_sma.csv", index=False)


if __name__ == "__main__":
    main()
