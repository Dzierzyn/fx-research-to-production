# Building the ML model as a DLL, plus the native conformance test.
#
# Requirements on macOS:  brew install mingw-w64
# On Windows: MSVC (cl /LD) or mingw, with the same flags.
#
#   make test    native C++ vs Python conformance test (runs locally)
#   make dll64   ml_model.dll for MetaTrader 5 (64-bit)
#   make dll32   mt4/ml_model.dll for MetaTrader 4 (32-bit)
#   make all     everything

CXX64 = x86_64-w64-mingw32-g++
CXX32 = i686-w64-mingw32-g++
FLAGS = -O2 -shared -static -s

all: test dll64 dll32

test: test_model.cpp ml_model.cpp model_params.h
	$(CXX) -O2 -o test_model test_model.cpp ml_model.cpp
	./test_model ../results/test_vectors.csv

dll64: ml_model.cpp model_params.h
	$(CXX64) $(FLAGS) -o ml_model.dll ml_model.cpp

# --kill-at: mingw decorates __stdcall symbols as "PredictProba@8";
# MT4 looks for the bare name "PredictProba", so the decoration has to go.
dll32: ml_model.cpp model_params.h
	mkdir -p mt4
	$(CXX32) $(FLAGS) -Wl,--kill-at -o mt4/ml_model.dll ml_model.cpp

clean:
	rm -f test_model ml_model.dll mt4/ml_model.dll
