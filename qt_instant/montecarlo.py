from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .config import QTInstantRules


@dataclass(frozen=True)
class MonteCarloSummary:
    n_sims: int
    p_target_before_dd: float
    median_days_to_target: float | None
    p25_days_to_target: float | None
    p75_days_to_target: float | None
    p_daily_loss_breach: float
    p_consistency_violation_given_target: float


def simulate_daily_bootstrap(
    *,
    daily_returns: np.ndarray,
    rules: QTInstantRules,
    initial_balance: float,
    n_sims: int = 20_000,
    max_days: int = 60,
    seed: int = 42,
) -> MonteCarloSummary:
    if daily_returns.ndim != 1:
        raise ValueError("daily_returns must be 1D")
    if len(daily_returns) == 0:
        raise ValueError("daily_returns is empty")

    rng = np.random.default_rng(seed)

    target = initial_balance * (1 + rules.profit_target_pct)
    total_floor = initial_balance * (1 - rules.total_loss_max_pct)

    hit = np.zeros(n_sims, dtype=bool)
    days_to_hit = np.full(n_sims, -1, dtype=int)
    daily_breach = np.zeros(n_sims, dtype=bool)
    consistency_violation = np.zeros(n_sims, dtype=bool)

    for s in range(n_sims):
        bal = float(initial_balance)
        daily_profits: list[float] = []

        for day in range(1, max_days + 1):
            day_start = bal
            r = float(rng.choice(daily_returns))
            pnl = day_start * r
            bal = day_start + pnl
            daily_profits.append(pnl)

            if bal < day_start * (1 - rules.daily_loss_max_pct):
                daily_breach[s] = True
                break
            if bal < total_floor:
                break
            if bal >= target:
                hit[s] = True
                days_to_hit[s] = day
                total_profit = bal - initial_balance
                if total_profit > 0:
                    max_day_profit = max([p for p in daily_profits if p > 0], default=0.0)
                    if max_day_profit > rules.consistency_max_share * total_profit:
                        consistency_violation[s] = True
                break

    p_target = float(hit.mean())
    p_daily = float(daily_breach.mean())
    if hit.any():
        d = days_to_hit[hit]
        median = float(np.median(d))
        p25 = float(np.quantile(d, 0.25))
        p75 = float(np.quantile(d, 0.75))
        p_cons = float(consistency_violation[hit].mean())
    else:
        median = p25 = p75 = None
        p_cons = 0.0

    return MonteCarloSummary(
        n_sims=n_sims,
        p_target_before_dd=p_target,
        median_days_to_target=median,
        p25_days_to_target=p25,
        p75_days_to_target=p75,
        p_daily_loss_breach=p_daily,
        p_consistency_violation_given_target=p_cons,
    )
