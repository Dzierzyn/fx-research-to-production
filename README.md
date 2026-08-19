# FX research-to-production pipeline — Python → C++ → MetaTrader

A miniature of the quant research workflow: prototype a signal in Python, reimplement it as a
dependency-free C++ library, prove the two agree bit-for-bit, and drive it from a live trading
platform. The point of this project is **the pipeline and its validation**, not the alpha —
both strategies below are documented as weak edges that would most likely not survive real costs.

*(Polish original of this document: [`README.pl.md`](README.pl.md))*

---

## Results at a glance

| | Rule-based | ML |
|---|---|---|
| Strategy | SMA(36, 240) crossover, EURUSD H1 | Logistic regression, next-bar direction |
| Selection | grid search, **in-sample** | threshold `tau` chosen on train only |
| Result | +281 pips over 3y, Sharpe 0.10, maxDD −1539 pips, 138 flips | **out-of-sample 2024:** +73 pips, Sharpe 0.10, 51 flips |
| Test metrics | — | accuracy 50.6%, AUC 0.51 |

Both are marginal. That is the expected outcome for this class of signal on hourly FX, and the
honest reporting of it is deliberate — the grid search returned a majority of negative cells and
they are kept in [`results/grid_sma.csv`](results/grid_sma.csv) rather than filtered out.

## Data

1,352,160 EURUSD M1 bars (2022–2024) pulled from the public Dukascopy feed by
[`python/download_data.py`](python/download_data.py), with zero OHLC inconsistencies. Resampled to
H1 for both strategies — at M1 the spread dominates any signal present.

Not committed (15 MB); regenerate with the script, it takes about 10 minutes.

## Methodology notes

**No look-ahead.** The signal is computed on a closed bar and the position is held through the
following bar (`position = signal.shift(1)`). Cost is charged on every position change:
`|Δposition| × spread/2`, so a full long→short flip pays the whole 1-pip spread.

**A label trap that had to be fixed.** Roughly 18% of H1 bars close exactly at the previous close
(quiet overnight hours). The naive label `close[t+1] > close[t]` therefore makes "not up" a 59%
majority class, and the model learns to simply sit short. Flat bars are excluded from training,
which restores a ~50/50 split; they are still traded in the backtest, so the evaluation stays honest.

**Time-based split, no leakage.** Train 2022–2023, test 2024. The decision threshold `tau` is
selected on the training period only; the reported figures are from the untouched test year.

**Features are deliberately restricted** to what can be recomputed from a plain array of closing
prices — returns over {1,2,4,8,24,48} bars and distance from SMA over {12,24,48,96,240} — because
every one of them has to be reproducible inside a C++ DLL with no library dependencies.

## The C++ leg

`train_ml.py` exports the fitted model — coefficients, feature means, standard deviations — into
[`dll/model_params.h`](dll/model_params.h), a plain C header. [`dll/ml_model.cpp`](dll/ml_model.cpp)
recomputes the features from the last 240 closes and exposes two symbols:

```c
double PredictProba(const double* closes, int n);            // P(next bar up), -1.0 on bad input
int    GetSignal   (const double* closes, int n, double tau); // +1 long / -1 short / 0 dead zone
```

Two levels of agreement are asserted:

| Check | Scope | Result |
|---|---|---|
| `dll/test_model.cpp` | 50 exported feature windows vs scikit-learn | **max error 2.2e-14** |
| `python/validate_dll.py` | full 2024 replayed bar-by-bar through the compiled library via `ctypes`, against the Python backtest | **7,534 bars, 0 divergent signals** |

The second check is the one that matters: it walks the out-of-sample year one bar at a time,
calling the same compiled code the Expert Advisor will call, and reconstructs the entire position
path — including the dead-zone hold behaviour — then compares it to the research backtest.

Cross-compiled from macOS with mingw-w64:

- `dll/ml_model.dll` — 64-bit PE32+, for MetaTrader 5
- `dll/mt4/ml_model.dll` — 32-bit PE32, built with `--kill-at` so MT4 resolves undecorated symbols

## Expert Advisors

[`mql/SimpleMA.mq5`](mql/SimpleMA.mq5) / `.mq4` port the SMA rules directly. `mql/ML_Strategy.mq5` /
`.mq4` call `GetSignal()` from the DLL instead, holding position in the dead zone exactly as the
backtest does. Changing the model means rerunning `train_ml.py` and `make -C dll all` — the DLL
API is stable, so the EAs do not need recompiling.

## Reproducing from scratch

```bash
python3 -m venv .venv && ./.venv/bin/pip install numpy pandas scikit-learn matplotlib requests
./.venv/bin/python python/download_data.py     # ~10 min
./.venv/bin/python python/backtest_ma.py       # grid search
./.venv/bin/python python/backtest_ma.py 36 240
cd python && ../.venv/bin/python train_ml.py && cd ..
c++ -O2 -dynamiclib -o dll/ml_model_native.dylib dll/ml_model.cpp
cd python && ../.venv/bin/python validate_dll.py && cd ..
brew install mingw-w64 && make -C dll all      # Windows DLLs for MT4/MT5
```

Deployment into a MetaTrader terminal (demo account, Strategy Tester, `Allow DLL imports`) is
documented step by step in [`README.pl.md`](README.pl.md).

## Limitations

- The SMA parameters were chosen **in-sample**; that number is an exercise, not an edge.
- The ML model has AUC 0.51. After swaps and slippage the realistic expectation is ~zero.
- Backtest runs on Dukascopy bid prices with a **fixed** 1-pip spread; no swaps, no slippage,
  no variable spread, no partial fills.
- Strategy Tester results will differ from the backtest — different broker data and a variable
  spread. Seeing *how much* they differ is part of the exercise.
