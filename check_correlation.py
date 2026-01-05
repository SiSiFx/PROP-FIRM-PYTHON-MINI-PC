"""
CHECK CORRELATION (PROXY HEDGE)
Analyzes the correlation between EURUSD and USDJPY to see if they can act as a "Proxy Hedge".
Hypothesis: Long EURUSD + Long USDJPY = Hedge on USD.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from qt_instant.data import load_ohlcv_csv
import pandas as pd
import numpy as np

def check_correlation():
    print("="*80)
    print("CORRELATION ANALYSIS: EURUSD vs USDJPY")
    print("="*80)
    
    # Load Data
    eur = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\EURUSD_M5.csv", "EURUSD", "M5").df['close']
    jpy = load_ohlcv_csv(r"C:\Users\SISI\prop-firm-validator\data\USDJPY_M5.csv", "USDJPY", "M5").df['close']
    
    # Align Data
    df = pd.concat([eur, jpy], axis=1, keys=['EURUSD', 'USDJPY']).dropna()
    
    # Calculate Returns
    rets = df.pct_change().dropna()
    
    # Correlation
    corr = rets['EURUSD'].corr(rets['USDJPY'])
    
    print(f"Data Points: {len(df)}")
    print(f"Correlation: {corr:.4f}")
    
    print("\nINTERPRETATION:")
    if corr < -0.5:
        print("Strong Negative Correlation. They move opposite.")
        print("Strategy: Long EURUSD + Long USDJPY is a HEDGE (Betting on USD Volatility).")
    elif corr > 0.5:
        print("Strong Positive Correlation. They move together.")
        print("Strategy: Long EURUSD + Short USDJPY is a HEDGE.")
    else:
        print("Weak Correlation. Not a reliable hedge.")

if __name__ == "__main__":
    check_correlation()
