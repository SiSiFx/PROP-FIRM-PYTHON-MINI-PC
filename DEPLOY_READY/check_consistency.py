"""
QT INSTANT CONSISTENCY TRACKER
Monitors daily profit distribution to ensure 25% rule compliance
QT Rule: No single trading day can exceed 25% of total profits at withdrawal time
"""

import MetaTrader5 as mt5
from datetime import datetime, timedelta
import pytz
import json

def analyze_consistency():
    """
    Analyze trading history to check 25% consistency rule
    Returns: (is_compliant, daily_breakdown, max_day_percentage)
    """
    
    if not mt5.initialize():
        print("MT5 initialization failed")
        return False, {}, 0
    
    # Get all history (from account start)
    now = datetime.now(pytz.utc)
    start = datetime(2020, 1, 1, tzinfo=pytz.utc)  # Far back enough
    
    deals = mt5.history_deals_get(start, now)
    
    if not deals or len(deals) == 0:
        print("No trading history found")
        return True, {}, 0
    
    # Group deals by day
    daily_pnl = {}
    total_profit = 0.0
    
    for deal in deals:
        # Only count closed positions
        if deal.entry != mt5.DEAL_ENTRY_OUT:
            continue
            
        # Convert timestamp to date
        deal_time = datetime.fromtimestamp(deal.time, tz=pytz.utc)
        day_key = deal_time.strftime("%Y-%m-%d")
        
        # Accumulate
        if day_key not in daily_pnl:
            daily_pnl[day_key] = 0.0
        daily_pnl[day_key] += deal.profit
        total_profit += deal.profit
    
    # Calculate percentages
    daily_percentages = {}
    max_day_pct = 0.0
    max_day_date = None
    
    for day, pnl in daily_pnl.items():
        if total_profit > 0:  # Only check if in profit overall
            pct = (pnl / total_profit) * 100
            daily_percentages[day] = {
                'profit': pnl,
                'percentage': pct
            }
            
            if pct > max_day_pct:
                max_day_pct = pct
                max_day_date = day
    
    # Check compliance
    is_compliant = max_day_pct <= 25.0 if total_profit > 0 else True
    
    # Print report
    print("\n" + "="*60)
    print("QT INSTANT CONSISTENCY REPORT")
    print("="*60)
    print(f"Total Profit: ${total_profit:.2f}")
    print(f"Trading Days: {len(daily_pnl)}")
    print(f"\nHighest Single Day: {max_day_date}")
    print(f"  Profit: ${daily_pnl.get(max_day_date, 0):.2f}")
    print(f"  Percentage: {max_day_pct:.1f}%")
    print(f"\nQT 25% Rule: {'✅ PASS' if is_compliant else '❌ FAIL'}")
    
    if not is_compliant:
        print(f"\n⚠️ WARNING: Single day profit ({max_day_pct:.1f}%) exceeds 25% limit!")
        print("   Withdrawal may be denied by QT Funded.")
        print("   Recommendation: Continue trading to dilute this percentage.")
    
    print("="*60)
    
    # Detailed breakdown
    print("\nDaily Breakdown (Top 5 Days):")
    sorted_days = sorted(daily_percentages.items(), 
                        key=lambda x: x[1]['percentage'], 
                        reverse=True)
    
    for i, (day, data) in enumerate(sorted_days[:5], 1):
        status = "⚠️" if data['percentage'] > 25 else "✅"
        print(f"{i}. {day}: ${data['profit']:.2f} ({data['percentage']:.1f}%) {status}")
    
    mt5.shutdown()
    
    return is_compliant, daily_percentages, max_day_pct

if __name__ == "__main__":
    analyze_consistency()
