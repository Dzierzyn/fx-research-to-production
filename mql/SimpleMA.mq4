//+------------------------------------------------------------------+
//| SimpleMA.mq4: port of the strategy from python/backtest_ma.py (MQL4)|
//| Long when SMA(fast) > SMA(slow) on a closed bar, short otherwise.|
//| Always in the market, the position flips on a crossover.         |
//| Run it on an EURUSD H1 chart.                                    |
//+------------------------------------------------------------------+
#property copyright "fx-research-to-production"
#property version   "1.00"
#property strict

input int    FastPeriod  = 36;
input int    SlowPeriod  = 240;
input double Lots        = 0.10;
input int    MagicNumber = 20260815;
input int    SlippagePts = 30;

// direction of this EA's current position: +1 long, -1 short, 0 none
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
   if(Time[0] == lastBar) return;   // one signal per bar, at its open
   lastBar = Time[0];

   double fast = iMA(NULL, 0, FastPeriod, 0, MODE_SMA, PRICE_CLOSE, 1);
   double slow = iMA(NULL, 0, SlowPeriod, 0, MODE_SMA, PRICE_CLOSE, 1);

   int want = fast > slow ? 1 : -1;
   if(want == CurrentDir()) return;

   CloseAll();
   RefreshRates();
   if(want == 1)
      OrderSend(Symbol(), OP_BUY,  Lots, Ask, SlippagePts, 0, 0, "sma-cross", MagicNumber, 0, clrNONE);
   else
      OrderSend(Symbol(), OP_SELL, Lots, Bid, SlippagePts, 0, 0, "sma-cross", MagicNumber, 0, clrNONE);
}
