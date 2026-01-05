"""
OUT-OF-SAMPLE VALIDATION
Proper ML validation with train/test split to detect overfitting
"""

import pandas as pd
import numpy as np
import random
import copy
import os

# Import the core simulation logic from optimize_ml
import sys
sys.path.insert(0, '.')
from optimize_ml import calculate_indicators, simulate, GENES, random_genome, crossover, mutate

def run_validation():
    print("="*60)
    print("OUT-OF-SAMPLE VALIDATION TEST")
    print("="*60)
    
    # Load data
    file_path = r"data\VANTAGE_NAS100, 5_fa8ff.csv"
    if not os.path.exists(file_path): 
        file_path = r"data\VANTAGE_NAS100, 5_34de9.csv"
    
    df_full = pd.read_csv(file_path)
    try: 
        df_full['time'] = pd.to_datetime(df_full['time'], unit='s')
    except: 
        pass
    
    print(f"\nFull Dataset: {len(df_full)} candles")
    
    # CRITICAL: Split chronologically (not random)
    # Use first 70% for training, last 30% for testing
    split_idx = int(len(df_full) * 0.70)
    
    df_train = df_full.iloc[:split_idx].copy().reset_index(drop=True)
    df_test = df_full.iloc[split_idx:].copy().reset_index(drop=True)
    
    print(f"Training Set: {len(df_train)} candles ({df_train['time'].min()} to {df_train['time'].max()})")
    print(f"Testing Set:  {len(df_test)} candles ({df_test['time'].min()} to {df_test['time'].max()})")
    
    print("\n" + "="*60)
    print("PHASE 1: OPTIMIZATION ON TRAINING DATA ONLY")
    print("="*60)
    
    # Run GA on TRAINING SET ONLY
    POP_SIZE = 40
    GENERATIONS = 20
    ELITISM = 4
    
    population = [random_genome() for _ in range(POP_SIZE)]
    best_train = None
    best_train_pnl = -999999
    
    for gen in range(GENERATIONS):
        print(f"\n🧬 Generation {gen+1}/{GENERATIONS}")
        
        scores = []
        for i, genome in enumerate(population):
            df_ind = calculate_indicators(df_train, genome)
            pnl = simulate(df_ind, genome)
            scores.append((pnl, genome))
            
            if i % 10 == 0: print(".", end="", flush=True)
        
        print("")
        scores.sort(key=lambda x: x[0], reverse=True)
        
        if scores[0][0] > best_train_pnl:
            best_train_pnl = scores[0][0]
            best_train = copy.deepcopy(scores[0][1])
            print(f"   🏆 New Train Best: ${best_train_pnl:.2f}")
        
        # Evolve
        new_pop = [scores[i][1] for i in range(ELITISM)]
        while len(new_pop) < POP_SIZE:
            p1 = random.choice(scores[:10])[1]
            p2 = random.choice(scores[:10])[1]
            child = crossover(p1, p2)
            child = mutate(child, mutation_rate=0.2)
            new_pop.append(child)
        population = new_pop
    
    print("\n" + "="*60)
    print("PHASE 2: TESTING ON UNSEEN DATA")
    print("="*60)
    
    # Test on UNSEEN test set
    df_test_ind = calculate_indicators(df_test, best_train)
    test_pnl = simulate(df_test_ind, best_train)
    
    print(f"\n📊 RESULTS:")
    print(f"   Training PnL:  ${best_train_pnl:.2f} (optimized on this)")
    print(f"   Testing PnL:   ${test_pnl:.2f} (UNSEEN data)")
    
    # Calculate degradation
    if best_train_pnl > 0:
        degradation = ((best_train_pnl - test_pnl) / best_train_pnl) * 100
        print(f"\n   Degradation: {degradation:.1f}%")
        
        if degradation < 20:
            print("   ✅ GOOD - Low overfitting")
        elif degradation < 40:
            print("   ⚠️ MODERATE - Some overfitting")
        else:
            print("   🚨 HIGH - Significant overfitting detected")
    
    print("\n" + "="*60)
    print("OPTIMAL PARAMETERS (from training):")
    print("="*60)
    for k, v in best_train.items():
        print(f"   {k}: {v}")
    
    print("\n" + "="*60)
    print("REALISTIC EXPECTATION:")
    print("="*60)
    print(f"   Conservative Estimate: ${test_pnl * 0.85:.2f} - ${test_pnl * 1.0:.2f}")
    print(f"   (Accounting for execution variance)")
    print("="*60)
    
    return best_train, best_train_pnl, test_pnl

if __name__ == "__main__":
    run_validation()
