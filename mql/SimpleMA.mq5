//+------------------------------------------------------------------+
//| SimpleMA.mq5: port of the strategy from python/backtest_ma.py    |
//| Long when SMA(fast) > SMA(slow) on a closed bar, short otherwise.|
//| Always in the market, the position flips on a crossover.         |
//| Run it on an EURUSD H1 chart.                                    |
//+------------------------------------------------------------------+
#property copyright "fx-research-to-production"
#property version   "1.00"
#property strict

#include <Trade/Trade.mqh>

input int    FastPeriod  = 36;
input int    SlowPeriod  = 240;
input double Lots        = 0.10;
input long   MagicNumber = 20260815;

CTrade   trade;
int      hFast = INVALID_HANDLE;
int      hSlow = INVALID_HANDLE;
datetime lastBar = 0;

int OnInit()
{
   trade.SetExpertMagicNumber(MagicNumber);
   hFast = iMA(_Symbol, _Period, FastPeriod, 0, MODE_SMA, PRICE_CLOSE);
   hSlow = iMA(_Symbol, _Period, SlowPeriod, 0, MODE_SMA, PRICE_CLOSE);
   if(hFast == INVALID_HANDLE || hSlow == INVALID_HANDLE)
      return INIT_FAILED;
   return INIT_SUCCEEDED;
}

// direction of this EA's current position: +1 long, -1 short, 0 none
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
   // the signal is computed once per bar, at its open (using the closed bar)
   datetime bar = iTime(_Symbol, _Period, 0);
   if(bar == lastBar) return;
   lastBar = bar;

   double fast[1], slow[1];
   if(CopyBuffer(hFast, 0, 1, 1, fast) != 1) return;  // shift 1 = the closed bar
   if(CopyBuffer(hSlow, 0, 1, 1, slow) != 1) return;

   int want = fast[0] > slow[0] ? 1 : -1;
   int have = CurrentDir();
   if(want == have) return;

   CloseAll();
   if(want == 1)  trade.Buy(Lots, _Symbol);
   else           trade.Sell(Lots, _Symbol);
}
