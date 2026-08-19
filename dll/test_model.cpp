// test_model.cpp: C++ vs Python conformance check.
// Reads results/test_vectors.csv (240-price windows plus the expected P from
// scikit-learn) and compares it against PredictProba from ml_model.cpp.
//
// Build and run (macOS/Linux):
//   c++ -O2 -o test_model test_model.cpp ml_model.cpp
//   ./test_model ../results/test_vectors.csv

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "model_params.h"

extern "C" double PredictProba(const double* closes, int n);

int main(int argc, char** argv) {
    const char* path = argc > 1 ? argv[1] : "../results/test_vectors.csv";
    std::ifstream in(path);
    if (!in) { std::fprintf(stderr, "Cannot open %s\n", path); return 1; }

    std::string line;
    std::getline(in, line);  // header

    int n_ok = 0, n_fail = 0;
    double max_err = 0.0;
    while (std::getline(in, line)) {
        std::stringstream ss(line);
        std::string cell;
        std::vector<double> vals;
        while (std::getline(ss, cell, ','))
            vals.push_back(std::strtod(cell.c_str(), nullptr));
        if (vals.size() != ML_WINDOW + 1) {
            std::fprintf(stderr, "Wrong number of columns: %zu\n", vals.size());
            return 1;
        }
        const double expected = vals.back();
        const double got = PredictProba(vals.data(), ML_WINDOW);
        const double err = std::fabs(got - expected);
        if (err > max_err) max_err = err;
        if (err < 1e-9) ++n_ok;
        else {
            ++n_fail;
            std::fprintf(stderr, "MISMATCH: expected %.12f got %.12f\n", expected, got);
        }
    }
    std::printf("OK: %d, FAIL: %d, max |err| = %.3g\n", n_ok, n_fail, max_err);
    return n_fail == 0 ? 0 : 1;
}
