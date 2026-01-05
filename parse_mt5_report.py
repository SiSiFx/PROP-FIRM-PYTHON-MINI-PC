"""
Extract trade history from MT5 HTML report
"""
from bs4 import BeautifulSoup
import re

# Read HTML
with open('data/ReportHistory-10349790.html', 'r', encoding='utf-16le') as f:
    html = f.read()

soup = BeautifulSoup(html, 'html.parser')

# Find all trade rows
print("="*70)
print("EXTRACTING TRADES FROM MT5 REPORT")
print("="*70)

# Find the table
tables = soup.find_all('table')
print(f"\nFound {len(tables)} tables in report")

# Parse trades table (usually the largest one with deal info)
trades = []
for table in tables:
    rows = table.find_all('tr')
    for row in rows:
        cells = row.find_all('td')
        if len(cells) >= 8:  # Trade row has many columns
            try:
                # Extract text from each cell
                data = [cell.get_text(strip=True) for cell in cells]
                # Check if it looks like a trade (has order number, time, etc.)
                if data and any('USTEC' in str(d) for d in data):
                    trades.append(data)
            except:
                pass

print(f"\nFound {len(trades)} USTEC trades")

# Display trades
print("\n" + "="*70)
print("TRADE DETAILS FROM MT5")
print("="*70)

for i, trade in enumerate(trades, 1):
    print(f"\n{i}. {' | '.join(trade[:10])}")  # First 10 columns

# Also try to find summary statistics
summary_text = soup.get_text()

# Look for key metrics
if 'Trades' in summary_text:
    # Try to extract total trades, wins, etc
    print("\n" + "="*70)
    print("SUMMARY FROM REPORT")
    print("="*70)
    
    # Search for patterns
    total_trades_match = re.search(r'Total\s*Trades[:\s]+(\d+)', summary_text, re.IGNORECASE)
    profit_match = re.search(r'(?:Net )?Profit[:\s]+([\d\s.,€\$-]+)', summary_text, re.IGNORECASE)
    
    if total_trades_match:
        print(f"Total Trades: {total_trades_match.group(1)}")
    if profit_match:
        print(f"Profit: {profit_match.group(1)}")

print("\n" + "="*70)
print("Save full HTML text for manual review if needed")
print("="*70)

# Save parsed text for easier review
with open('data/report_text.txt', 'w', encoding='utf-8') as f:
    f.write(soup.get_text())

print("✅ Saved report text to data/report_text.txt")
print("\nReview that file to find all trades!")
