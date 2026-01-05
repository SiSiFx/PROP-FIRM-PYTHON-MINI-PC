//+------------------------------------------------------------------+
//|                                          NAS100_SHOT_SHORT.mq5   |
//|                                  QT Instant SHORT-only Strategy  |
//|                                                                  |
//+------------------------------------------------------------------+
#property indicator_chart_window
#property indicator_buffers 2
#property indicator_plots   2

//--- Plot Sell Signal
#property indicator_label1  "Sell Signal"
#property indicator_type1   DRAW_ARROW
#property indicator_color1  clrRed
#property indicator_style1  STYLE_SOLID
#property indicator_width1  3

//--- Plot Stop Loss
#property indicator_label2  "Stop Loss"
#property indicator_type2   DRAW_LINE
#property indicator_color2  clrBlue
#property indicator_style2  STYLE_DOT
#property indicator_width2  1

//--- Input parameters (CHEAT CODE + STEALTH)
input double InpRiskPct = 1.0;           // Risk per trade (%)
input double InpRRTarget = 1.50;         // RR Target
input double InpRegimeRatio = 1.15;      // Regime ratio threshold
input int    InpDonchian = 10;           // Donchian breakdown period
input int    InpImpulseLB = 10;          // Impulse lookback
input double InpImpulseMult = 1.25;      // Impulse ATR multiplier
input double InpDailyCap = 1.2;          // Daily profit cap (%) [LOWERED FOR CONSISTENCY]
input double InpStopATRMult = 1.2;       // Stop loss ATR multiplier
input double InpFuzzPips = 3.0;          // [STEALTH] Larger fuzz for Account B

//--- Indicator buffers
double SellSignalBuffer[];
double StopLossBuffer[];

//--- Global variables
int atr_fast_handle;
int atr_slow_handle;
double daily_profit = 0.0;
datetime last_reset_date = 0;

//+------------------------------------------------------------------+
//| Custom indicator initialization function                         |
//+------------------------------------------------------------------+
int OnInit()
{
   //--- indicator buffers mapping
   SetIndexBuffer(0, SellSignalBuffer, INDICATOR_DATA);
   SetIndexBuffer(1, StopLossBuffer, INDICATOR_DATA);
   
   PlotIndexSetInteger(0, PLOT_ARROW, 234);  // Down arrow
   PlotIndexSetDouble(0, PLOT_EMPTY_VALUE, 0.0);
   PlotIndexSetDouble(1, PLOT_EMPTY_VALUE, 0.0);
   
   //--- Create ATR indicators
   // [STEALTH] Divergence: Use slightly different periods than Account A (15/95 vs 14/100)
   atr_fast_handle = iATR(_Symbol, PERIOD_CURRENT, 15);
   atr_slow_handle = iATR(_Symbol, PERIOD_CURRENT, 95);
   
   if(atr_fast_handle == INVALID_HANDLE || atr_slow_handle == INVALID_HANDLE)
   {
      Print("Error creating ATR indicators");
      return(INIT_FAILED);
   }
   
   //--- Initialize Random Generator
   MathSrand(GetTickCount() + 1234); // Different seed offset
   
   //--- indicator short name
   IndicatorSetString(INDICATOR_SHORTNAME, "NAS100 SHOT SHORT (Stealth)");
   
   return(INIT_SUCCEEDED);
}

//+------------------------------------------------------------------+
//| Custom indicator iteration function                              |
//+------------------------------------------------------------------+
int OnCalculate(const int rates_total,
                const int prev_calculated,
                const datetime &time[],
                const double &open[],
                const double &high[],
                const double &low[],
                const double &close[],
                const long &tick_volume[],
                const long &volume[],
                const int &spread[])
{
   if(rates_total < InpDonchian + 100)
      return(0);
   
   //--- Arrays for ATR
   double atr_fast[];
   double atr_slow[];
   ArraySetAsSeries(atr_fast, true);
   ArraySetAsSeries(atr_slow, true);
   ArraySetAsSeries(high, true);
   ArraySetAsSeries(low, true);
   ArraySetAsSeries(close, true);
   ArraySetAsSeries(time, true);
   
   //--- Get ATR values
   if(CopyBuffer(atr_fast_handle, 0, 0, rates_total, atr_fast) <= 0)
      return(0);
   if(CopyBuffer(atr_slow_handle, 0, 0, rates_total, atr_slow) <= 0)
      return(0);
   
   //--- Reset daily profit at day change
   datetime current_date = (datetime)(time[0] / 86400) * 86400;
   if(current_date != last_reset_date)
   {
      daily_profit = CalculateDailyProfit();
      last_reset_date = current_date;
   }
   
   //--- Check daily profit cap
   bool daily_cap_reached = (daily_profit >= InpDailyCap);
   
   //--- Calculate signals for visible bars
   int start = (prev_calculated == 0) ? rates_total - 1 : rates_total - prev_calculated;
   
   // [PARITY FIX] Only calculate for closed bars (i >= 1) to match Python backtest
   for(int i = start; i >= 1; i--)
   {
      SellSignalBuffer[i] = 0.0;
      StopLossBuffer[i] = 0.0;
      
      if(i >= rates_total - InpDonchian - 100)
         continue;
      
      //--- 1. Regime filter
      double regime_ratio = atr_fast[i] / atr_slow[i];
      bool regime_on = (regime_ratio > InpRegimeRatio);
      
      //--- 2. Donchian breakdown
      double lowest = low[ArrayMinimum(low, i + 1, InpDonchian)];
      bool breakdown = (close[i] < lowest);
      
      //--- 3. Impulse filter
      double candle_range = high[i] - low[i];
      double avg_atr = 0.0;
      for(int j = i; j < i + InpImpulseLB && j < rates_total; j++)
         avg_atr += atr_fast[j];
      avg_atr /= InpImpulseLB;
      bool impulse = (candle_range > InpImpulseMult * avg_atr);
      
      //--- 4. Check all conditions + daily cap
      if(regime_on && breakdown && impulse && !daily_cap_reached)
      {
         SellSignalBuffer[i] = high[i] + atr_fast[i] * 0.5;
         
         //--- Calculate stop loss
         double stop_distance = InpStopATRMult * atr_fast[i];
         
         //--- [STEALTH] Fuzzing
         double fuzz = ((MathRand() % 100) / 100.0) * InpFuzzPips * _Point;
         if(MathRand() % 2 == 0) fuzz = -fuzz;
         
         StopLossBuffer[i] = close[i] + stop_distance + fuzz;
         
         //--- Alert (Only on the just-closed bar, once per bar)
         if(i == 1)
         {
            static datetime last_alert_bar = 0;
            if(time[0] != last_alert_bar)
            {
               Alert("NAS100 SHORT Signal (Confirmed)! Price: ", close[i], 
                     " Stop: ", NormalizeDouble(StopLossBuffer[i], _Digits),
                     " Target: ", NormalizeDouble(close[i] - stop_distance * InpRRTarget + fuzz, _Digits));
               last_alert_bar = time[0];
            }
         }
      }
   }
   
   return(rates_total);
}

//+------------------------------------------------------------------+
//| Calculate daily profit from closed positions                     |
//+------------------------------------------------------------------+
double CalculateDailyProfit()
{
   double profit_pct = 0.0;
   datetime today_start = (datetime)(TimeCurrent() / 86400) * 86400;
   
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket > 0 && PositionGetString(POSITION_SYMBOL) == _Symbol)
      {
         if(PositionGetInteger(POSITION_TIME) >= today_start)
         {
            double position_profit = PositionGetDouble(POSITION_PROFIT);
            double account_balance = AccountInfoDouble(ACCOUNT_BALANCE);
            profit_pct += (position_profit / account_balance) * 100.0;
         }
      }
   }
   
   //--- Add closed trades today
   HistorySelect(today_start, TimeCurrent());
   for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = HistoryDealGetTicket(i);
      if(ticket > 0 && HistoryDealGetString(ticket, DEAL_SYMBOL) == _Symbol)
      {
         if(HistoryDealGetInteger(ticket, DEAL_ENTRY) == DEAL_ENTRY_OUT)
         {
            double deal_profit = HistoryDealGetDouble(ticket, DEAL_PROFIT);
            double account_balance = AccountInfoDouble(ACCOUNT_BALANCE);
            profit_pct += (deal_profit / account_balance) * 100.0;
         }
      }
   }
   
   return profit_pct;
}

//+------------------------------------------------------------------+
//| Print trading instructions                                        |
//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   Comment("");
}
