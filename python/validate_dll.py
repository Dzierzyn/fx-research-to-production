"""
End-to-end validation: a simulation of what the EA will do inside MetaTrader.

The same C++ code that goes into ml_model.dll is compiled as a native library
(a macOS .dylib), loaded through ctypes, and for EVERY H1 bar of 2024 we call
GetSignal(the last 240 closes, tau), exactly as ML_Strategy.mq5 does. The
reconstructed position path is then compared 1:1 against the Python backtest
(train_ml.backtest_signal).

Building the library:
    c++ -O2 -dynamiclib -o dll/ml_model_native.dylib dll/ml_model.cpp
"""

import ctypes
from pathlib import Path

import numpy as np
import pandas as pd

from backtest_ma import load_h1
from train_ml import build_features, backtest_signal, WINDOW, TRAIN_END

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "dll" / "ml_model_native.dylib"
TAU = 0.04

lib = ctypes.CDLL(str(LIB))
lib.GetSignal.restype = ctypes.c_int
lib.GetSignal.argtypes = [ctypes.POINTER(ctypes.c_double), ctypes.c_int, ctypes.c_double]
lib.PredictProba.restype = ctypes.c_double
lib.PredictProba.argtypes = [ctypes.POINTER(ctypes.c_double), ctypes.c_int]


def main() -> None:
    h1 = load_h1()
    close = h1["close"]
    closes = np.ascontiguousarray(close.to_numpy(), dtype=np.float64)

    # test range: 2024, but with a full window of history
    test_mask = close.index >= TRAIN_END
    test_pos = np.where(test_mask)[0]

    # --- the "EA" path: signal from C++ for every bar, ffill inside the dead zone
    sig_cpp = np.zeros(len(test_pos))
    prev = 0.0
    for j, p in enumerate(test_pos):
        window = closes[p - WINDOW + 1: p + 1]
        s = lib.GetSignal(window.ctypes.data_as(ctypes.POINTER(ctypes.c_double)),
                          WINDOW, TAU)
        prev = float(s) if s != 0 else prev
        sig_cpp[j] = prev

    # --- the "research" path: sklearn predictions plus backtest_signal from train_ml
    import pickle
    from sklearn.linear_model import LogisticRegression  # noqa: F401 (for the reader)
    # we reproduce the predictions exactly as in train_ml.py
    X = build_features(close)
    valid = X.notna().all(axis=1) & close.shift(-1).notna()
    X = X[valid]
    # model parameters come from the C header, which is the source of truth for the DLL
    header = (ROOT / "dll" / "model_params.h").read_text()

    def parse_array(name):
        block = header.split(name + "[ML_N_FEATURES] = {")[1].split("}")[0]
        return np.array([float(v) for v in block.replace("\n", " ").split(",") if v.strip()])

    mean, std, coef = parse_array("ML_MEAN"), parse_array("ML_STD"), parse_array("ML_COEF")
    intercept = float(header.split("ML_INTERCEPT = ")[1].split(";")[0])

    Xt = X[X.index >= TRAIN_END]
    z = intercept + (((Xt - mean) / std) * coef).sum(axis=1)
    proba = pd.Series(1.0 / (1.0 + np.exp(-z)), index=Xt.index)
    bt = backtest_signal(close[Xt.index], proba, TAU)

    # --- signal comparison (note: bt["position"] is shifted by one bar,
    # so we compare sig_cpp[t] against position[t+1])
    sig_py = bt["position"].shift(-1).to_numpy()

    # align the indices: test_pos refers to close, Xt.index to X after dropna
    common = close.index[test_pos].intersection(Xt.index)
    cpp = pd.Series(sig_cpp, index=close.index[test_pos]).loc[common].to_numpy()
    py = pd.Series(sig_py, index=Xt.index).loc[common].to_numpy()

    ok = np.isfinite(py)
    n_diff = int((cpp[ok] != py[ok]).sum())
    print(f"Bars compared: {ok.sum()}, divergent signals: {n_diff}")
    if n_diff == 0:
        print("OK: the C++ path (the future EA) reproduces the Python backtest 1:1.")
    else:
        print("WARNING: there are divergences, check the implementation.")


if __name__ == "__main__":
    main()
