"""
DATA QUALITY CHECK
Analyzes the volatility and trendiness of the NAS100 data to ensure it's representative.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from qt_instant.data import load_ohlcv_csv
import pandas as pd
import numpy as np

def analyze_data():
    print("="*80)
    print("DATA QUALITY ANALYSIS")
    print("="*80)
    
    # Load Data
    nas = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\NAS100_M5.csv", "NAS100", "M5")
    df = nas.df
    
    start = df.index[0]
    end = df.index[-1]
    duration = (end - start).days
    
    print(f"Start Date: {start}")
    print(f"End Date:   {end}")
    print(f"Duration:   {duration} days")
    print(f"Total Bars: {len(df)}")
    
    # Calculate Daily Returns
    df['date'] = df.index.date
    daily_close = df.groupby('date')['close'].last()
    daily_rets = daily_close.pct_change().dropna()
    
    # Volatility (Annualized)
    daily_vol = daily_rets.std()
    annual_vol = daily_vol * np.sqrt(252)
    
    print(f"\nVOLATILITY:")
    print(f"  Daily Vol:  {daily_vol:.2%}")
    print(f"  Annual Vol: {annual_vol:.2%} (Typical NAS100 is 20-30%)")
    
    # Trendiness (Directional Bias)
    total_return = (daily_close.iloc[-1] / daily_close.iloc[0]) - 1
    up_days = (daily_rets > 0).sum()
    down_days = (daily_rets < 0).sum()
    
    print(f"\nTREND:")
    print(f"  Total Return: {total_return:.2%}")
    print(f"  Up Days:      {up_days} ({up_days/len(daily_rets):.1%})")
    print(f"  Down Days:    {down_days} ({down_days/len(daily_rets):.1%})")
    
    if 0.15 < annual_vol < 0.40:
        print("\n[PASS] Volatility is within normal range.")
    else:
        print("\n[WARN] Volatility is unusual.")
        
    if 0.40 < (up_days/len(daily_rets)) < 0.60:
        print("[PASS] Market is balanced (not purely one-sided).")
    else:
        print("[WARN] Market is strongly biased.")

if __name__ == "__main__":
    analyze_data()
