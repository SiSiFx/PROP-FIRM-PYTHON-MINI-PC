"""
Retroactive Test of Vision Entry Judge with MTF Charts
Tests the AI filtering on the 15 historical trades (Dec 23 - Jan 5)
to see if the broader context would have improved performance.
"""
import pandas as pd
import os
import json
from datetime import datetime
from vision_entry_judge import VisionEntryJudge
from backtest_engine import load_and_resample_data, calculate_indicators

def run_mtf_vision_test():
    print("="*80)
    print("🔬 RETROACTIVE MTF VISION TEST - LAST 15 TRADES")
    print("="*80)
    
    # 1. Setup
    api_key = os.getenv('OPENROUTER_API_KEY')
    if not api_key:
        print("❌ ERROR: OPENROUTER_API_KEY not found.")
        return
        
    judge = VisionEntryJudge(api_key=api_key)
    
    # 2. Load Data
    # We need a long history for H4 resampling
    data_file = 'data/QT_USTEC_M15_20260105.csv'
    df = load_and_resample_data(data_file, 'M15')
    
    # Parameters for the 15 trades
    params = {
        'regime_threshold': 1.1,
        'donchian': 15,
        'impulse_lookback': 10,
        'impulse_mult': 1.25,
        'stop_atr': 1.5,
        'reward_ratio': 3.0
    }
    df = calculate_indicators(df, params)
    
    # 3. Define the 15 historical signals (EXACT DATES from test_ai_on_past_trades.py)
    trades_to_test = [
        {"date": "2025-12-23 16:45", "type": "LONG", "is_win": False},
        {"date": "2025-12-23 16:57", "type": "LONG", "is_win": False},
        {"date": "2025-12-24 18:15", "type": "LONG", "is_win": False},
        {"date": "2025-12-29 10:45", "type": "SHORT", "is_win": True},
        {"date": "2025-12-29 16:00", "type": "SHORT", "is_win": False},
        {"date": "2025-12-29 16:45", "type": "LONG", "is_win": False},
        {"date": "2025-12-29 16:52", "type": "LONG", "is_win": False},
        {"date": "2025-12-30 17:00", "type": "LONG", "is_win": False},
        {"date": "2025-12-30 17:10", "type": "LONG", "is_win": False},
        {"date": "2025-12-31 18:00", "type": "SHORT", "is_win": False},
        {"date": "2025-12-31 22:15", "type": "SHORT", "is_win": False},
        {"date": "2026-01-02 17:15", "type": "SHORT", "is_win": True},
        {"date": "2026-01-02 18:00", "type": "SHORT", "is_win": False},
        {"date": "2026-01-05 14:00", "type": "LONG", "is_win": False},
        {"date": "2026-01-05 18:00", "type": "SHORT", "is_win": False},
    ]
    
    results = []
    total_saved = 0
    total_executed = 0
    total_wins = 0
    
    print(f"Testing {len(trades_to_test)} historical trades...")
    
    for i, t_info in enumerate(trades_to_test):
        trade_dt = pd.to_datetime(t_info['date'])
        signal_type = t_info['type']
        is_win = t_info['is_win']
        
        # Find closest bar in df
        # Find index where df['time'] <= trade_dt
        mask = df['time'] <= trade_dt
        if not mask.any():
            print(f"Skipping {trade_dt} - no data before this date.")
            continue
            
        last_idx = df[mask].index[-1]
        
        print(f"\n--- Trade #{i+1} | {trade_dt} | {signal_type} ---")
        
        # Send data UP TO this bar
        df_slice = df.loc[:last_idx].copy()
        
        # Call the vision judge
        print(f"🤖 AI Vision analyzing MTF context (Zoom Out)...")
        try:
            judgment = judge.judge_entry_with_vision(df_slice, signal_type, results)
        except Exception as e:
            print(f"Error during judgment: {e}")
            continue
        
        status = "APPROVED" if judgment['should_take'] else "REJECTED"
        print(f"Result: {status} (Score: {judgment['quality_score']})")
        print(f"AI Reasoning: {judgment['reason']}")
        
        outcome = ""
        if judgment['should_take']:
            total_executed += 1
            if is_win:
                total_wins += 1
                outcome = "✅ WIN (+$150)"
            else:
                outcome = "❌ LOSS (-$50)"
                total_saved -= 50
        else:
            outcome = "🛡️ SKIPPED"
            if not is_win:
                total_saved += 50
                print("💰 SAVED $50 by avoiding loss!")
            else:
                print("⚠️ Missed a win...")
        
        results.append({
            'id': i+1,
            'time': trade_dt.strftime('%Y-%m-%d %H:%M'),
            'type': signal_type,
            'judgment': judgment,
            'outcome': outcome,
            'is_win': is_win
        })

    # 4. Final Report
    print("\n" + "="*80)
    print("📈 FINAL REPORT: MTF VISION FILTERING PERFORMANCE")
    print("="*80)
    print(f"Total Signals Detected: {len(trades_to_test)}")
    print(f"Signals Approved: {total_executed}")
    print(f"Signals Rejected: {len(trades_to_test) - total_executed}")
    print(f"New Win Rate: {(total_wins/total_executed*100):.1f}%" if total_executed > 0 else "N/A")
    print(f"Total Losses Avoided: ${total_saved}")
    
    if total_saved > 100:
        print("\n🏆 VERDICT: AI Vision with MTF significantly improves performance!")
        print("This filtering layer would likely help PASS a prop firm challenge by reducing drawdown.")
    else:
        print("\n⚖️ VERDICT: Marginal improvement. Need further prompt tuning.")

if __name__ == "__main__":
    run_mtf_vision_test()
