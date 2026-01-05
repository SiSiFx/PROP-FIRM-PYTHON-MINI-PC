import pandas as pd

# Load 14-day results
df14 = pd.read_csv('out_sim_best_duo_14d/sim_duo_NAS100_EURZAR_M5_14d.csv')
successful14 = df14[df14['either_ok'] == True]

print("=== SIMULATION RESULTS SUMMARY ===")
print(f"\n14-day horizon ({len(df14)} windows):")
print(f"  P(A payout) = {df14['a_ok'].mean():.3f}")
print(f"  P(B payout) = {df14['b_ok'].mean():.3f}") 
print(f"  P(Either payout) = {df14['either_ok'].mean():.3f}")
print(f"  Successful windows: {len(successful14)}/{len(df14)}")

if len(successful14) > 0:
    times = successful14['a_days_to_hit'].dropna()
    print(f"  Time to payout: min={times.min():.1f}d, median={times.median():.1f}d, max={times.max():.1f}d")

# Load 21-day results
df21 = pd.read_csv('out_sim_best_duo_21d/sim_duo_NAS100_EURZAR_M5_21d.csv')
successful21 = df21[df21['either_ok'] == True]

print(f"\n21-day horizon ({len(df21)} windows):")
print(f"  P(A payout) = {df21['a_ok'].mean():.3f}")
print(f"  P(B payout) = {df21['b_ok'].mean():.3f}")
print(f"  P(Either payout) = {df21['either_ok'].mean():.3f}")
print(f"  Successful windows: {len(successful21)}/{len(df21)}")

if len(successful21) > 0:
    times = successful21['a_days_to_hit'].dropna()
    print(f"  Time to payout: min={times.min():.1f}d, median={times.median():.1f}d, max={times.max():.1f}d")

print(f"\n=== STRATEGY PARAMETERS ===")
print("NAS100 SHOT: risk=0.006, RR=2.0, regime=1.25, donchian=40, impulse_lb=30, impulse_mult=1.25")
print("EURZAR RANGE: risk=0.004, z=2.0, regime=1.1, RR_cap=1.25")
print("\nCosts: $2/lot/side commission, NAS100 spread=1.2pts, EURZAR spread=80pips, slippage=0.1")
