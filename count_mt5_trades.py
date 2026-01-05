"""
Count actual Dec 23 - Jan 5 trades from MT5 report text
"""
from datetime import datetime

# Read report text
with open('data/report_text.txt', 'r', encoding='utf-8') as f:
    text = f.read()

# Find all lines with USTEC and dates in Dec 23 - Jan 5 range
lines = text.split('\n')

print("="*70)
print("TRADES FROM MT5 REPORT: Dec 23 - Jan 5, 2026")
print("="*70)

# Filter for USTEC trades in the period
trades = []
for line in lines:
    if 'USTEC' not in line:
        continue
    
    # Look for dates in format 2025.12.23 to 2026.01.05
    if ('2025.12.23' in line or '2025.12.24' in line or '2025.12.25' in line or 
        '2025.12.26' in line or '2025.12.27' in line or '2025.12.28' in line or
        '2025.12.29' in line or '2025.12.30' in line or '2025.12.31' in line or
        '2026.01.01' in line or '2026.01.02' in line or '2026.01.03' in line or
        '2026.01.04' in line or '2026.01.05' in line):
        
        # Check if it's an entry or exit (has "buy" or "sell" and "in" or "out")
        if (('buy' in line.lower() or 'sell' in line.lower()) and 
            ('market' in line.lower() or 'filled' in line.lower())):
            trades.append(line)

print(f"\nFound {len(trades)} USTEC trade entries in period")
print("\nFirst 30 entries:")
print("-"*70)

for i, trade in enumerate(trades[:30], 1):
    # Clean up the line
    clean = ' '.join(trade.split())
    print(f"{i:2d}. {clean[:120]}")

# Try to count actual trades (pairs of in/out)
# Each trade = 1 "in" order + 1 "out" order
entries = [t for t in trades if ' in ' in t or 'market' in t.lower()]
exits = [t for t in trades if ' out ' in t or '[sl ' in t.lower() or '[tp' in t.lower()]

print("\n" + "="*70)
print("ANALYSIS")
print("="*70)
print(f"Total trade entries: {len(trades)}")
print(f"'in' orders (entries): {len([t for t in trades if ' in ' in t])}")
print(f"'out' orders (exits): {len([t for t in trades if ' out ' in t])}")
print(f"SL/TP triggers: {len([t for t in trades if '[sl ' in t.lower() or '[tp' in t.lower()])}")

# Estimate actual completed trades
# Each completed trade = entry + exit
estimated_trades = min(len([t for t in trades if ' in ' in t]), 
                       len([t for t in trades if ' out ' in t or '[sl ' in t.lower() or '[tp' in t.lower()]))

print(f"\nEstimated completed trades: ~{estimated_trades}")
print(f"Backtest predicted: 9 trades")
print(f"Live report said: 15 trades")
print(f"\nDiscrepancy: {estimated_trades - 9} trades difference from backtest")

print("\n" + "="*70)
print("NEXT STEP")
print("="*70)
print("Need to manually review the MT5 HTML report in browser to count exact trades")
print("The HTML table shows all entries/exits clearly")
print(f"\nOpen: data/ReportHistory-10349790.html in Chrome")
