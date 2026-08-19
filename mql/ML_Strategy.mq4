//+------------------------------------------------------------------+
//| ML_Strategy.mq4: ML strategy calling the model from the DLL (MQL4)|
//| This is the variant from the exercise: the old MQL4 strategy with its|
//| rules replaced by a call into the DLL holding the ML model.      |
//|                                                                  |
//| Requirements:                                                    |
//|  - ml_model.dll (32-bit! MT4 is 32-bit) in MQL4/Libraries        |
//|  - build: i686-w64-mingw32-g++ ... -Wl,--kill-at (see dll/Makefile);|
//|    without --kill-at, MT4 will not find the symbols              |
//|  - Tools -> Options -> Expert Advisors -> Allow DLL imports      |
//|  - an EURUSD H1 chart                                            |
//+------------------------------------------------------------------+
#property copyright "fx-research-to-production"
#property version   "1.00"
#property strict

#import "ml_model.dll"
double PredictProba(double &closes[], int n);
int    GetSignal(double &closes[], int n, double tau);
#import

#define ML_WINDOW 240

input double Tau         = 0.04;   // dead zone around p=0.5 (from train_ml.py)
input double Lots        = 0.10;
input int    MagicNumber = 20260816;
input int    SlippagePts = 30;

int CurrentDir()
{
   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      if(!OrderSelect(i, SELECT_BY_POS, MODE_TRADES)) continue;
      if(OrderSymbol() != Symbol() || OrderMagicNumber() != MagicNumber) continue;
      if(OrderType() == OP_BUY)  return 1;
      if(OrderType() == OP_SELL) return -1;
   }
   return 0;
}

void CloseAll()
{
   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      if(!OrderSelect(i, SELECT_BY_POS, MODE_TRADES)) continue;
      if(OrderSymbol() != Symbol() || OrderMagicNumber() != MagicNumber) continue;
      RefreshRates();
      if(OrderType() == OP_BUY)
         OrderClose(OrderTicket(), OrderLots(), Bid, SlippagePts, clrNONE);
      else if(OrderType() == OP_SELL)
         OrderClose(OrderTicket(), OrderLots(), Ask, SlippagePts, clrNONE);
   }
}

void OnTick()
{
   static datetime lastBar = 0;
   if(Time[0] == lastBar) return;
   lastBar = Time[0];

   if(Bars < ML_WINDOW + 1) return;

   // Close[] is indexed from the newest bar; the DLL wants it from the oldest.
   // closes[0] = Close[240] (oldest), closes[239] = Close[1] (the closed one).
   double closes[ML_WINDOW];
   for(int i = 0; i < ML_WINDOW; i++)
      closes[i] = Close[ML_WINDOW - i];

   int want = GetSignal(closes, ML_WINDOW, Tau);
   if(want == 0) return;              // dead zone: hold the current position
   if(want == CurrentDir()) return;

   CloseAll();
   RefreshRates();
   if(want == 1)
      OrderSend(Symbol(), OP_BUY,  Lots, Ask, SlippagePts, 0, 0, "ml-dll", MagicNumber, 0, clrNONE);
   else
      OrderSend(Symbol(), OP_SELL, Lots, Bid, SlippagePts, 0, 0, "ml-dll", MagicNumber, 0, clrNONE);

   PrintFormat("ML p=%.4f -> position %d", PredictProba(closes, ML_WINDOW), want);
}
