# Mały projekt od Mikołaja — FX: Python → C++ DLL → MetaTrader

Namiastka pracy quant researchera/deva wg planu Mikołaja: research w Pythonie,
potem implementacja produkcyjna (C++/MQL) i test na platformie brokera.

## Co już jest zrobione (automatycznie)

### 1. Dane
`python/download_data.py` pobiera darmowe świece minutowe **EURUSD 2022–2024**
z publicznego feedu Dukascopy (1 352 160 świec M1, zero niespójności OHLC)
→ `data/eurusd_m1.csv.gz`.

### 2. Prosta strategia (wersja podstawowa)
`python/backtest_ma.py` — przecięcie średnich SMA na H1 (dane M1 resamplowane;
na M1 spread zjada wszystko). Sygnał na zamkniętej świecy, wejście na otwarciu
następnej (zero look-ahead), koszt 1 pip spreadu na pełną zmianę pozycji.

Grid-search: prawie wszystko na minusie (tak ma być — to lekcja), najlepsza
para **SMA(36, 240): +281 pipsów w 3 lata, Sharpe 0.10, maxDD −1539 pipsów,
138 zmian pozycji**. Działa słabo, ale działa i na plusie — zgodnie ze specyfikacją :)
Uwaga: parametry wybrane in-sample, więc traktować jako ćwiczenie, nie edge.

### 3. Model ML (wersja advanced)
`python/train_ml.py` — regresja logistyczna przewidująca kierunek następnej
świecy H1. Cechy liczone **wyłącznie z tablicy cen zamknięcia** (żeby dały się
odtworzyć w C++): zwroty za {1,2,4,8,24,48} świec + odległość ceny od SMA
{12,24,48,96,240}.

- Podział czasowy: train 2022–2023, test 2024 (out-of-sample, bez leakage).
- Pułapka, którą złapaliśmy po drodze: ~18% świec H1 ma close identyczne
  z poprzednim (ciche godziny nocne). Naiwna etykieta `close[t+1] > close[t]`
  daje wtedy 59% klasy „nie-wzrost" i model uczy się po prostu siedzieć na
  shorcie. Po odfiltrowaniu płaskich świec z treningu klasy są 50/50.
- Wynik: acc 50.6%, AUC 0.51 na teście (typowa, słaba krawędź dla H1 FX).
  Próg decyzyjny tau=0.04 wybrany **wyłącznie na train**.
- **Out-of-sample 2024: +73 pipsy, Sharpe 0.10, 51 zmian pozycji** — znowu:
  słabo, ale działa i na plusie.

### 4. Model niezależny od Pythona (C++ DLL)
- `train_ml.py` eksportuje skalibrowany model do `dll/model_params.h`
  (wagi, średnie, odchylenia — zwykły nagłówek C).
- `dll/ml_model.cpp` — czysty C++ bez zależności: liczy cechy z tablicy 240
  zamknięć i zwraca `PredictProba()` / `GetSignal()` („coś in, coś out").
- `dll/test_model.cpp` — porównanie z sklearn na 50 wektorach testowych:
  **maks. błąd 2.2e-14** ✓
- `python/validate_dll.py` — symulacja EA: cały 2024 świeca po świecy przez
  funkcję C++ (przez ctypes na natywnej .dylib) vs backtest Pythona:
  **7534 świece, 0 rozbieżności** ✓
- Skompilowane cross-kompilatorem mingw-w64 na Macu:
  - `dll/ml_model.dll` — 64-bit (PE32+) → **MetaTrader 5**
  - `dll/mt4/ml_model.dll` — 32-bit (PE32, `--kill-at` żeby MT4 widział gołe
    nazwy symboli) → **MetaTrader 4**
- `dll/Makefile` — `make test`, `make dll64`, `make dll32`.

### 5. Expert Advisory (MQL)
- `mql/SimpleMA.mq5` / `mql/SimpleMA.mq4` — port strategii SMA(36,240),
  te same reguły co backtest (sygnał na zamkniętej świecy, flip pozycji).
- `mql/ML_Strategy.mq5` / `mql/ML_Strategy.mq4` — zamiast reguł SMA wołają
  `GetSignal()` z DLL-ki; w strefie martwej trzymają pozycję (jak backtest).

## Co musisz zrobić ręcznie (checklist)

1. **Zainstaluj MetaTradera 5** (na Macu oficjalny instalator MetaQuotes działa
   przez wbudowane Wine; alternatywnie MT4 od brokera). Załóż **konto demo**
   u dowolnego brokera z serwerem MT5 (np. w samym terminalu:
   File → Open an Account → wybierz brokera → Demo).
2. **Prosta strategia:** skopiuj `mql/SimpleMA.mq5` do folderu danych
   terminala (`File → Open Data Folder`) → `MQL5/Experts/`, otwórz MetaEditor
   (F4), skompiluj (F7). Przetestuj w **Strategy Testerze** (View → Strategy
   Tester: EURUSD, H1, 2022–2024) i porównaj charakter equity z
   `results/equity_sma_36_240.png` (nie będzie identyczna — inne dane brokera,
   swap, zmienny spread — ale kształt powinien być podobny). Potem przeciągnij
   EA na wykres EURUSD H1 na koncie demo.
3. **Strategia ML:** skopiuj `dll/ml_model.dll` do `MQL5/Libraries/`,
   a `mql/ML_Strategy.mq5` do `MQL5/Experts/` i skompiluj. W
   Tools → Options → Expert Advisors zaznacz **Allow DLL imports**.
   Przetestuj w Strategy Testerze na EURUSD H1, okres 2024
   (to nasz out-of-sample), porównaj z `results/equity_ml_oos.png`.
4. **Wariant MT4** (dokładnie to opisywał Mikołaj): pliki `.mq4` do
   `MQL4/Experts/`, a `dll/mt4/ml_model.dll` (32-bit!) do `MQL4/Libraries/`.
5. Jak coś zmienisz w modelu → `python/train_ml.py` (regeneruje
   `model_params.h`) → `make -C dll all` → rekompilacja EA nie jest potrzebna
   (API DLL się nie zmienia), wystarczy podmienić DLL i zrestartować EA.

## Odtworzenie wyników od zera

```bash
python3 -m venv .venv && ./.venv/bin/pip install numpy pandas scikit-learn matplotlib requests
./.venv/bin/python python/download_data.py     # ~10 min
./.venv/bin/python python/backtest_ma.py       # grid search
./.venv/bin/python python/backtest_ma.py 36 240
cd python && ../.venv/bin/python train_ml.py && cd ..
c++ -O2 -dynamiclib -o dll/ml_model_native.dylib dll/ml_model.cpp
cd python && ../.venv/bin/python validate_dll.py && cd ..
brew install mingw-w64 && make -C dll all      # windowsowe DLL-ki
```

## Uczciwe zastrzeżenia (żeby Mikołaj nie marudził)

- Oba wyniki „na plusie" to **słabe** edge; SMA wybrane in-sample, ML ma AUC
  0.51 — na realnym rynku po swapach i poślizgach to najpewniej ~zero.
  Ale celem ćwiczenia był **pipeline**, nie alpha.
- Backtest na cenach bid Dukascopy, koszt = stały spread 1 pip; brak swapów
  i poślizgów.
- Test w Strategy Testerze da inne liczby niż backtest (inne dane, zmienny
  spread) — to normalne i warto samemu zobaczyć, o ile.
