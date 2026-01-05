import json
import matplotlib.pyplot as plt
import pandas as pd
import sys

def generate_chart():
    try:
        with open('simulation_results.json', 'r') as f:
            data = json.load(f)
    except FileNotFoundError:
        print("Error: simulation_results.json not found.")
        sys.exit(1)

    trades_a = data.get('trades_a', [])
    trades_b = data.get('trades_b', [])
    
    # Combine trades
    all_trades = []
    
    for t in trades_a:
        all_trades.append({'time': t['time'], 'result': t['result'], 'profile': 'Sniper (A)'})
        
    for t in trades_b:
        all_trades.append({'time': t['time'], 'result': t['result'], 'profile': 'Scalper (B)'})
        
    # Sort by time
    all_trades.sort(key=lambda x: x['time'])
    
    if not all_trades:
        print("No trades found.")
        return

    # Create Equity Curve data
    times = []
    equity = []
    current_balance = 0
    
    for t in all_trades:
        current_balance += t['result']
        times.append(pd.to_datetime(t['time']))
        equity.append(current_balance)
        
    # Plotting
    plt.figure(figsize=(10, 6))
    plt.plot(times, equity, marker='o', linestyle='-', color='#38bdf8', label='Total PnL')
    
    # Color background dark
    plt.style.use('dark_background')
    ax = plt.gca()
    ax.set_facecolor('#1e293b')
    plt.gcf().set_facecolor('#0f172a')
    
    plt.title('Simulation PnL Curve', color='white', fontsize=16)
    plt.xlabel('Date', color='white')
    plt.ylabel('Profit / Loss ($)', color='white')
    plt.grid(True, color='#334155', linestyle='--')
    plt.xticks(rotation=45, color='white')
    plt.yticks(color='white')
    plt.legend()
    plt.tight_layout()
    
    plt.savefig('simulation_chart.png')
    print("Chart saved to simulation_chart.png")

if __name__ == "__main__":
    generate_chart()
