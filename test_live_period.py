"""
Test strategy sur les données EXACTES de Dec 23 - Jan 5
Pour voir si backtest reproduit le 27% win rate observé en live
"""
import pandas as pd
import numpy as np
from backtest_engine import load_and_resample_data, calculate_indicators, backtest

print("="*70)
print("BACKTEST SUR PÉRIODE LIVE: Dec 23 - Jan 5, 2026")
print("="*70)

# Charger les données fraîches
df = load_and_resample_data('data/QT_USTEC_M15_20260105.csv', 'M15')

print(f"\nDonnées chargées: {len(df)} chandeliers")
print(f"De: {pd.to_datetime(df['time'].min(), unit='s')}")
print(f"À: {pd.to_datetime(df['time'].max(), unit='s')}")

# Filtrer pour Dec 23 - Jan 5
df['dt'] = pd.to_datetime(df['time'], unit='s')
start_date = pd.Timestamp('2025-12-23')
end_date = pd.Timestamp('2026-01-05 23:59:59')

df_period = df[(df['dt'] >= start_date) & (df['dt'] <= end_date)].copy()

print(f"\nPériode live (Dec 23 - Jan 5): {len(df_period)} chandeliers")
print(f"De: {df_period['dt'].min()}")
print(f"À: {df_period['dt'].max()}")

# Paramètres actuels
params = {
    'regime_threshold': 1.1,
    'donchian': 15,
    'impulse_lookback': 10,
    'impulse_mult': 1.25,
    'stop_atr': 1.5,
    'reward_ratio': 3.0
}

# Calculer indicateurs
df_ind = calculate_indicators(df_period, params)

print(f"\nAprès calcul des indicateurs: {len(df_ind)} chandeliers")

# Backtest
balance, trades = backtest(df_ind, params, initial_balance=10000)

# Résultats
wins = [t for t in trades if t['result'] == 'TP']
losses = [t for t in trades if t['result'] == 'SL']

win_rate = len(wins) / len(trades) * 100 if trades else 0
total_pnl = balance - 10000

print("\n" + "="*70)
print("RÉSULTATS DU BACKTEST")
print("="*70)
print(f"Total trades:     {len(trades)}")
print(f"Wins:            {len(wins)} ({win_rate:.1f}%)")
print(f"Losses:          {len(losses)} ({100-win_rate:.1f}%)")
print(f"P&L:             ${total_pnl:+.2f}")
print(f"Balance finale:  ${balance:.2f}")

print("\n" + "="*70)
print("COMPARAISON: BACKTEST vs LIVE")
print("="*70)
print(f"{'Métrique':<20} {'Live Réel':<15} {'Backtest':<15} {'Écart'}")
print("-"*70)
print(f"{'Total trades':<20} {'15':<15} {len(trades):<15} {len(trades)-15:+d}")
print(f"{'Win rate':<20} {'27%':<15} {win_rate:.1f}%{'':<11} {win_rate-27:+.1f}%")
print(f"{'Wins':<20} {'4':<15} {len(wins):<15} {len(wins)-4:+d}")
print(f"{'Losses':<20} {'11':<15} {len(losses):<15} {len(losses)-11:+d}")
print(f"{'Account change':<20} {'-2.8%':<15} {total_pnl/100:.1f}%{'':<11} {(total_pnl/100)+2.8:+.1f}%")

print("\n" + "="*70)
print("ANALYSE")
print("="*70)

# Vérifier si les signaux correspondent
if abs(len(trades) - 15) <= 2:
    print("✅ Nombre de trades SIMILAIRE (+/- 2)")
else:
    print(f"❌ Nombre de trades DIFFÉRENT (écart: {abs(len(trades)-15)})")

if abs(win_rate - 27) <= 5:
    print("✅ Win rate SIMILAIRE (+/- 5%)")
else:
    print(f"❌ Win rate DIFFÉRENT (écart: {abs(win_rate-27):.1f}%)")

if abs((total_pnl/100) - (-2.8)) <= 1:
    print("✅ P&L SIMILAIRE (+/- 1%)")
else:
    print(f"❌ P&L DIFFÉRENT (écart: {abs((total_pnl/100)+2.8):.1f}%)")

print("\n" + "="*70)
print("CONCLUSION")
print("="*70)

if abs(len(trades) - 15) <= 2 and abs(win_rate - 27) <= 5:
    print("✅ BACKTEST REPRODUIT LES RÉSULTATS LIVE!")
    print("   → Stratégie fonctionne comme prévu")
    print("   → Le 27% win rate est réel (pas un bug)")
    print("   → Problème = marché défavorable (fêtes)")
    print("\n📊 Recommandation: CONTINUER et attendre marché normal (Jan 6+)")
elif len(trades) < 10:
    print("⚠️ PAS ASSEZ DE SIGNAUX dans le backtest")
    print("   → Données manquantes?")
    print("   → Vérifier que CSV contient toute la période")
else:
    print("❌ BACKTEST NE REPRODUIT PAS LES RÉSULTATS LIVE")
    print("   → Différence entre données live et CSV")
    print("   → OU bug dans le code live trader")
    print("\n🔍 Recommandation: Analyser les logs trade par trade")

# Afficher détails des trades
print(f"\n{'='*70}")
print("DÉTAILS DES TRADES (backtest)")
print(f"{'='*70}")
for i, t in enumerate(trades[:15], 1):  # Premier 15 trades
    result_icon = "✅" if t['result'] == 'TP' else "❌"
    print(f"{i:2d}. {result_icon} {t['type']:5s} | Entry: {pd.to_datetime(t['entry_time'], unit='s').strftime('%m-%d %H:%M')} | "
          f"Result: {t['result']:2s} | P&L: ${t['pnl']:+7.2f} | Balance: ${t['balance']:.2f}")

print(f"\n💡 Comparez ces trades avec vos logs live pour identifier les différences!")
