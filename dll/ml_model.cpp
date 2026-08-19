// ml_model.cpp: the model calibrated in Python (logistic regression), embedded
// in plain C++ with no dependency on Python whatsoever.
//
// API ("something in, something out"):
//   PredictProba(closes, n) -> P(next bar closes up)
//     closes: array of closing prices, closes[0] oldest, closes[n-1] newest
//     n >= ML_WINDOW (240); the last ML_WINDOW prices are used
//     returns -1.0 on invalid input
//   GetSignal(closes, n, tau) -> +1 long / -1 short / 0 dead zone
//
// Building:
//   MT5 (64-bit): x86_64-w64-mingw32-g++ -O2 -shared -static -o ml_model.dll ml_model.cpp
//   MT4 (32-bit): i686-w64-mingw32-g++   -O2 -shared -static -o ml_model.dll ml_model.cpp
//   local test (macOS/Linux): see test_model.cpp

#include <cmath>
#include <cstddef>

#include "model_params.h"

#if defined(_WIN32)
  #define ML_EXPORT extern "C" __declspec(dllexport)
  #define ML_CALL __stdcall
#else
  #define ML_EXPORT extern "C"
  #define ML_CALL
#endif

// Features identical to python/train_ml.py::build_features, in order:
// ret_k for k in ML_RET_LAGS, then sma_k for k in ML_SMA_WINDOWS.
static bool compute_features(const double* c, int n, double* f) {
    if (n < ML_WINDOW) return false;
    const int t = n - 1;
    int idx = 0;
    for (int i = 0; i < ML_N_RET_LAGS; ++i) {
        const int k = ML_RET_LAGS[i];
        if (c[t - k] == 0.0) return false;
        f[idx++] = c[t] / c[t - k] - 1.0;
    }
    for (int i = 0; i < ML_N_SMA_WINDOWS; ++i) {
        const int k = ML_SMA_WINDOWS[i];
        double sum = 0.0;
        for (int j = t - k + 1; j <= t; ++j) sum += c[j];
        const double sma = sum / k;
        if (sma == 0.0) return false;
        f[idx++] = c[t] / sma - 1.0;
    }
    return idx == ML_N_FEATURES;
}

ML_EXPORT double ML_CALL PredictProba(const double* closes, int n) {
    if (closes == nullptr || n < ML_WINDOW) return -1.0;
    double f[ML_N_FEATURES];
    if (!compute_features(closes, n, f)) return -1.0;

    double z = ML_INTERCEPT;
    for (int i = 0; i < ML_N_FEATURES; ++i) {
        if (ML_STD[i] == 0.0) return -1.0;
        z += ML_COEF[i] * (f[i] - ML_MEAN[i]) / ML_STD[i];
    }
    return 1.0 / (1.0 + std::exp(-z));
}

ML_EXPORT int ML_CALL GetSignal(const double* closes, int n, double tau) {
    const double p = PredictProba(closes, n);
    if (p < 0.0) return 0;
    if (p > 0.5 + tau) return 1;
    if (p < 0.5 - tau) return -1;
    return 0;
}
