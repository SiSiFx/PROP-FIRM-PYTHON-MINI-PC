"""
AI Entry Judge - Retroactive Testing
Test l'IA sur les 15 trades réels passés pour voir si elle aurait pu améliorer le win rate
"""
import os
from entry_quality_judge import EntryQualityJudge

# =============================================================================
# LES 15 TRADES RÉELS (Dec 23 - Jan 5)
# =============================================================================

REAL_TRADES = [
    {
        'date': '2025-12-23 16:50',
        'type': 'LONG',
        'entry_price': 25437.29,
        'sl': 25400,  # Approximatif
        'tp': 25500,
        'result': 'SL',
        'pnl': -28,
        'market_context': {
            'volatility': 'choppy',
            'regime': True,
            'impulse': True
        }
    },
    {
        'date': '2025-12-23 16:57',
        'type': 'LONG',
        'entry_price': 25408.81,
        'sl': 25370,
        'tp': 25480,
        'result': 'SL',
        'pnl': -28,
        'market_context': {
            'volatility': 'choppy',
            'regime': True,
            'impulse': True
        }
    },
    {
        'date': '2025-12-24 18:15',
        'type': 'LONG',
        'entry_price': 25583.96,
        'sl': 25540,
        'tp': 25680,
        'result': 'SL',
        'pnl': -28,
        'market_context': {
            'volatility': 'holiday',
            'regime': True,
            'impulse': False
        }
    },
    {
        'date': '2025-12-29 10:45',
        'type': 'SHORT',
        'entry_price': 25563.68,
        'sl': 25600,
        'tp': 25400,
        'result': 'TP',  # WIN!
        'pnl': 145,
        'market_context': {
            'volatility': 'normal',
            'regime': True,
            'impulse': True
        }
    },
    {
        'date': '2025-12-29 16:00',
        'type': 'SHORT',
        'entry_price': 25505.36,
        'sl': 25540,
        'tp': 25350,
        'result': 'SL',
        'pnl': -30,
        'market_context': {
            'volatility': 'choppy',
            'regime': True,
            'impulse': False
        }
    },
    {
        'date': '2025-12-29 16:45',
        'type': 'LONG',
        'entry_price': 25490.44,
        'sl': 25450,
        'tp': 25600,
        'result': 'SL',
        'pnl': -45,
        'market_context': {
            'volatility': 'choppy',
            'regime': True,
            'impulse': True
        }
    },
    {
        'date': '2025-12-29 16:52',
        'type': 'LONG',
        'entry_price': 25450.77,
        'sl': 25410,
        'tp': 25550,
        'result': 'SL',
        'pnl': -37,
        'market_context': {
            'volatility': 'choppy',
            'regime': True,
            'impulse': False
        }
    },
    {
        'date': '2025-12-30 17:00',
        'type': 'LONG',
        'entry_price': 25494.43,
        'sl': 25455,
        'tp': 25600,
        'result': 'SL',
        'pnl': -36,
        'market_context': {
            'volatility': 'choppy',
            'regime': True,
            'impulse': True
        }
    },
    {
        'date': '2025-12-30 17:10',
        'type': 'LONG',
        'entry_price': 25457.61,
        'sl': 25418,
        'tp': 25560,
        'result': 'SL',
        'pnl': -37,
        'market_context': {
            'volatility': 'choppy',
            'regime': True,
            'impulse': False
        }
    },
    {
        'date': '2025-12-31 18:00',
        'type': 'SHORT',
        'entry_price': 25386.17,
        'sl': 25425,
        'tp': 25250,
        'result': 'SL',
        'pnl': -42,
        'market_context': {
            'volatility': 'choppy',
            'regime': True,
            'impulse': True
        }
    },
    {
        'date': '2025-12-31 22:15',
        'type': 'SHORT',
        'entry_price': 25326.01,
        'sl': 25365,
        'tp': 25180,
        'result': 'SL',
        'pnl': -38,
        'market_context': {
            'volatility': 'choppy',
            'regime': True,
            'impulse': True
        }
    },
    {
        'date': '2026-01-02 17:15',
        'type': 'SHORT',
        'entry_price': 25456.16,
        'sl': 25495,
        'tp': 25280,
        'result': 'TP',  # WIN!
        'pnl': 145,
        'market_context': {
            'volatility': 'normal',
            'regime': True,
            'impulse': True
        }
    },
    {
        'date': '2026-01-02 18:00',
        'type': 'SHORT',
        'entry_price': 25264.66,
        'sl': 25305,
        'tp': 25100,
        'result': 'SL',
        'pnl': -53,
        'market_context': {
            'volatility': 'choppy',
            'regime': True,
            'impulse': False
        }
    },
    {
        'date': '2026-01-05 14:00',
        'type': 'LONG',
        'entry_price': 25400,
        'sl': 25360,
        'tp': 25500,
        'result': 'SL',
        'pnl': -28,
        'market_context': {
            'volatility': 'choppy',
            'regime': True,
            'impulse': False
        }
    },
    {
        'date': '2026-01-05 18:00',
        'type': 'SHORT',
        'entry_price': 25300,
        'sl': 25340,
        'tp': 25150,
        'result': 'SL',
        'pnl': -35,
        'market_context': {
            'volatility': 'choppy',
            'regime': False,
            'impulse': False
        }
    },
]


def test_ai_on_past_trades():
    """
    Teste l'IA sur tous les trades passés
    Voir si l'IA aurait pu filtrer les mauvais trades
    """
    
    print("="*80)
    print("🧪 AI ENTRY JUDGE - RETROACTIVE TEST")
    print("Testing AI on 15 real trades (Dec 23 - Jan 5)")
    print("="*80)
    
    api_key = os.getenv('OPENROUTER_API_KEY')
    if not api_key:
        print("\n⚠️ No OpenRouter API key - using fallback rules")
        judge = EntryQualityJudge(api_key="dummy")
        use_ai = False
    else:
        judge = EntryQualityJudge(api_key=api_key)
        use_ai = True
    
    # Track results
    ai_approved = []
    ai_rejected = []
    
    # Simulate recent performance for each trade
    for i, trade in enumerate(REAL_TRADES):
        print(f"\n{'='*80}")
        print(f"Trade #{i+1}: {trade['date']} - {trade['type']}")
        print(f"Entry: ${trade['entry_price']:.2f} | Result: {trade['result']} | P&L: ${trade['pnl']:+.2f}")
        print(f"{'='*80}")
        
        # Get performance before this trade
        past_trades = REAL_TRADES[:i]
        if past_trades:
            wins = len([t for t in past_trades if t['result'] == 'TP'])
            win_rate = wins / len(past_trades) * 100
            consecutive_losses = 0
            for t in reversed(past_trades):
                if t['result'] == 'SL':
                    consecutive_losses += 1
                else:
                    break
        else:
            win_rate = 100
            consecutive_losses = 0
        
        # Prepare data for AI
        signal_data = {
            'type': trade['type'],
            'entry_price': trade['entry_price'],
            'sl': trade['sl'],
            'tp': trade['tp'],
            'regime': trade['market_context']['regime'],
            'impulse': trade['market_context']['impulse'],
            'donchian_breakout': True
        }
        
        market_data = {
            'current_price': trade['entry_price'],
            'high_24h': trade['entry_price'] + 100,
            'low_24h': trade['entry_price'] - 100,
            'atr': 50,
            'volatility': trade['market_context']['volatility']
        }
        
        recent_performance = {
            'last_10_trades': [t['result'] for t in past_trades[-10:]],
            'win_rate': win_rate,
            'consecutive_losses': consecutive_losses
        }
        
        # Judge
        if use_ai:
            judgment = judge.judge_entry(signal_data, market_data, recent_performance)
        else:
            judgment = judge._fallback_judgment(signal_data, market_data, recent_performance)
        
        # Display judgment
        print(f"\n🤖 AI JUDGMENT:")
        print(f"   Quality Score: {judgment['quality_score']}/100")
        print(f"   Should Take: {judgment['should_take']}")
        print(f"   Reason: {judgment['reason']}")
        print(f"   Confidence: {judgment['confidence']}%")
        
        # Track decision
        if judgment['should_take']:
            ai_approved.append(trade)
            print(f"\n   ✅ AI APPROVED → Actual Result: {trade['result']}")
        else:
            ai_rejected.append(trade)
            print(f"\n   ❌ AI REJECTED → Would have avoided: {trade['result']} (${trade['pnl']:+.2f})")
    
    # FINAL ANALYSIS
    print("\n" + "="*80)
    print("📊 FINAL ANALYSIS")
    print("="*80)
    
    # Original performance
    original_wins = len([t for t in REAL_TRADES if t['result'] == 'TP'])
    original_win_rate = original_wins / len(REAL_TRADES) * 100
    original_pnl = sum(t['pnl'] for t in REAL_TRADES)
    
    # AI-filtered performance
    if ai_approved:
        ai_wins = len([t for t in ai_approved if t['result'] == 'TP'])
        ai_win_rate = ai_wins / len(ai_approved) * 100
        ai_pnl = sum(t['pnl'] for t in ai_approved)
    else:
        ai_wins = 0
        ai_win_rate = 0
        ai_pnl = 0
    
    print("\n🔴 ORIGINAL (all 15 trades):")
    print(f"   Trades: {len(REAL_TRADES)}")
    print(f"   Wins: {original_wins}")
    print(f"   Win Rate: {original_win_rate:.1f}%")
    print(f"   Total P&L: ${original_pnl:+.2f}")
    
    print("\n🟢 AI-FILTERED (only approved trades):")
    print(f"   Trades Approved: {len(ai_approved)}")
    print(f"   Trades Rejected: {len(ai_rejected)}")
    print(f"   Wins: {ai_wins}")
    print(f"   Win Rate: {ai_win_rate:.1f}%")
    print(f"   Total P&L: ${ai_pnl:+.2f}")
    
    print("\n📈 IMPROVEMENT:")
    win_rate_improvement = ai_win_rate - original_win_rate
    pnl_improvement = ai_pnl - original_pnl
    
    print(f"   Win Rate: {original_win_rate:.1f}% → {ai_win_rate:.1f}% ({win_rate_improvement:+.1f}%)")
    print(f"   P&L: ${original_pnl:+.2f} → ${ai_pnl:+.2f} ({pnl_improvement:+.2f})")
    
    if len(ai_approved) > 0:
        print(f"   Trades Reduced: {len(REAL_TRADES)} → {len(ai_approved)} ({-len(ai_rejected)} trades)")
    
    # Detailed rejected trades
    print("\n" + "="*80)
    print("❌ TRADES AI WOULD HAVE REJECTED:")
    print("="*80)
    for i, trade in enumerate(ai_rejected, 1):
        print(f"{i}. {trade['date']} - {trade['type']} - {trade['result']} (${trade['pnl']:+.2f})")
        print(f"   Volatility: {trade['market_context']['volatility']}")
    
    # Summary
    print("\n" + "="*80)
    print("💡 CONCLUSION")
    print("="*80)
    
    if ai_win_rate > original_win_rate:
        print("✅ L'IA AURAIT AMÉLIORÉ LA PERFORMANCE!")
        print(f"   En rejetant {len(ai_rejected)} trades, le win rate passe de {original_win_rate:.1f}% à {ai_win_rate:.1f}%")
        if ai_pnl > original_pnl:
            print(f"   P&L aurait été meilleur: ${ai_pnl:+.2f} vs ${original_pnl:+.2f}")
        else:
            print(f"   Mais P&L serait moins bon (moins de trades = moins de gains aussi)")
    elif len(ai_approved) == 0:
        print("⚠️ L'IA AURAIT REJETÉ TOUS LES TRADES!")
        print("   Cela suggère que les conditions étaient globalement mauvaises (choppy market)")
    else:
        print("❌ L'IA N'AURAIT PAS AMÉLIORÉ SIGNIFICATIVEMENT")
        print(f"   Win rate: {original_win_rate:.1f}% → {ai_win_rate:.1f}%")


if __name__ == "__main__":
    test_ai_on_past_trades()
