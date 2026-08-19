//+------------------------------------------------------------------+
//| ML_Strategy.mq5: ML strategy calling the model from the DLL (C++)|
//| Model: logistic regression calibrated in python/train_ml.py and  |
//| embedded in dll/ml_model.cpp. The EA passes the last 240 closing |
//| prices and the DLL returns P(up) and the signal.                 |
//|                                                                  |
//| Requirements:                                                    |
//|  - ml_model.dll (64-bit!) in the MQL5/Libraries directory        |
//|  - Tools -> Options -> Expert Advisors -> Allow DLL imports      |
//|  - an EURUSD H1 chart                                            |
//+------------------------------------------------------------------+
#property copyright "fx-research-to-production"
#property version   "1.00"
#property strict

#include <Trade/Trade.mqh>

#import "ml_model.dll"
double PredictProba(const double &closes[], int n);
int    GetSignal(const double &closes[], int n, double tau);
#import

#define ML_WINDOW 240

input double Tau         = 0.04;   // dead zone around p=0.5 (from train_ml.py)
input double Lots        = 0.10;
input long   MagicNumber = 20260816;

CTrade   trade;
datetime lastBar = 0;

int OnInit()
{
   trade.SetExpertMagicNumber(MagicNumber);
   return INIT_SUCCEEDED;
}

int CurrentDir()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol &&
         PositionGetInteger(POSITION_MAGIC) == MagicNumber)
         return PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1;
   }
   return 0;
}

void CloseAll()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) == _Symbol &&
         PositionGetInteger(POSITION_MAGIC) == MagicNumber)
         trade.PositionClose(ticket);
   }
}

void OnTick()
{
   datetime bar = iTime(_Symbol, _Period, 0);
   if(bar == lastBar) return;
   lastBar = bar;

   // 240 closed bars, closes[0] oldest -> closes[239] the last closed one
   double closes[];
   ArraySetAsSeries(closes, false);
   if(CopyClose(_Symbol, _Period, 1, ML_WINDOW, closes) != ML_WINDOW)
      return;

   int want = GetSignal(closes, ML_WINDOW, Tau);
   if(want == 0) return;              // dead zone: hold the current position

   int have = CurrentDir();
   if(want == have) return;

   CloseAll();
   if(want == 1)  trade.Buy(Lots, _Symbol);
   else           trade.Sell(Lots, _Symbol);

   PrintFormat("ML p=%.4f -> position %d", PredictProba(closes, ML_WINDOW), want);
}
