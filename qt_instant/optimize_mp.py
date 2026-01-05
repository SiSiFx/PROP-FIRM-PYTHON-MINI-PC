from __future__ import annotations

from dataclasses import asdict

import pandas as pd

import numpy as np

from .config import EngineConfig, QTInstantRules, RangeMeanReversionParams, ShotMomentumParams, SymbolCosts
from .data import load_ohlcv_csv
from .engine import run_backtest
from .montecarlo import simulate_daily_bootstrap
from .strategies import RangeMeanReversion, ShotMomentum


_DF: pd.DataFrame | None = None
_SYMBOL: str | None = None
_TF: str | None = None
_COSTS: SymbolCosts | None = None


def worker_init(csv_path: str, symbol: str, tf: str, spread: float, slippage: float, commission_per_side: float) -> None:
    global _DF, _SYMBOL, _TF, _COSTS
    o = load_ohlcv_csv(csv_path, symbol=symbol, timeframe=tf)
    _DF = o.df
    _SYMBOL = symbol
    _TF = tf
    _COSTS = SymbolCosts(spread=float(spread), slippage=float(slippage), commission_per_side=float(commission_per_side))


def score(metrics: dict) -> float:
    payout = 1.0 if metrics.get("payout_eligible") else 0.0
    total_breach = 1.0 if metrics.get("total_loss", {}).get("breached") else 0.0
    daily_breach = 1.0 if metrics.get("daily_loss", {}).get("breached") else 0.0
    cons_pass = 1.0 if metrics.get("consistency_pass") else 0.0
    days_hit = metrics.get("days_to_hit_5pct")
    days_hit = float(days_hit) if days_hit is not None else 999.0

    mc = metrics.get("montecarlo", {}) or {}
    p = float(mc.get("p_target_before_dd", 0.0) or 0.0)
    med = mc.get("median_days_to_target")
    med = float(med) if med is not None else 999.0
    p_cons = float(mc.get("p_consistency_violation_given_target", 0.0) or 0.0)

    s = 1000.0 * payout
    s += 200.0 * cons_pass
    s += 300.0 * p
    s -= 5.0 * days_hit
    s -= 2.0 * med
    s -= 600.0 * p_cons
    s -= 500.0 * total_breach
    s -= 200.0 * daily_breach
    return float(s)


def trial_worker(payload: dict[str, object]) -> dict[str, object]:
    df = _DF
    if df is None:
        raise RuntimeError("worker_init() was not called")

    costs = _COSTS
    if costs is None:
        raise RuntimeError("worker_init() did not set costs")

    strategy = str(payload["strategy"])
    symbol = str(payload["symbol"])
    tf = str(payload["tf"])
    daily_profit_cap = float(payload["daily_profit_cap"])
    mc_sims = int(payload["mc_sims"])
    mc_max_days = int(payload["mc_max_days"])
    seed = int(payload["seed"])
    trial = int(payload["trial"])

    engine_cfg = EngineConfig(initial_balance=10_000.0, daily_profit_cap_pct=daily_profit_cap)

    if strategy == "shot":
        params = ShotMomentumParams(**payload["params"])  # type: ignore[arg-type]
        strat = ShotMomentum(params)
    else:
        params = RangeMeanReversionParams(**payload["params"])  # type: ignore[arg-type]
        strat = RangeMeanReversion(params)

    feats = strat.prepare(df)
    res = run_backtest(
        df,
        symbol=symbol,
        timeframe=tf,
        strategy=strat,
        features=feats,
        engine_cfg=engine_cfg,
        costs=costs,
    )
    if mc_sims > 0:
        daily_returns = _daily_returns_from_trades(
            ohlc_index=df.index, trades_df=res.trades, initial_balance=float(res.metrics.get("initial_balance", 10_000.0))
        )
        if len(daily_returns) > 0:
            rules = (
                QTInstantRules(**res.metrics["rules"]) if isinstance(res.metrics.get("rules"), dict) else EngineConfig().rules
            )
            mc = simulate_daily_bootstrap(
                daily_returns=daily_returns,
                rules=rules,
                initial_balance=float(res.metrics.get("initial_balance", 10_000.0)),
                n_sims=mc_sims,
                max_days=mc_max_days,
                seed=seed,
            )
            res.metrics["montecarlo"] = {
                "n_sims": mc.n_sims,
                "p_target_before_dd": mc.p_target_before_dd,
                "median_days_to_target": mc.median_days_to_target,
                "p25_days_to_target": mc.p25_days_to_target,
                "p75_days_to_target": mc.p75_days_to_target,
                "p_daily_loss_breach": mc.p_daily_loss_breach,
                "p_consistency_violation_given_target": mc.p_consistency_violation_given_target,
            }

    m = res.metrics
    row: dict[str, object] = {
        "trial": trial,
        "strategy": strategy,
        "symbol": symbol,
        "tf": tf,
        "daily_profit_cap": daily_profit_cap,
        "spread": float(costs.spread),
        "slippage": float(costs.slippage),
        "commission_per_side": float(costs.commission_per_side),
        "payout_eligible": bool(m.get("payout_eligible")),
        "consistency_pass": bool(m.get("consistency_pass")),
        "days_to_hit_5pct": m.get("days_to_hit_5pct"),
        "profit_pct_at_check": float(m.get("profit_pct_at_check", 0.0)),
        "max_total_drawdown_pct": float(m.get("max_total_drawdown_pct", 0.0)),
        "max_daily_drawdown_pct": float(m.get("max_daily_drawdown_pct", 0.0)),
        "mc_sims": mc_sims,
        "mc_max_days": mc_max_days,
    }

    if strategy == "shot":
        row.update(
            {
                "shot_risk": params.risk_per_trade_pct,
                "shot_rr": params.rr_target,
                "shot_regime": params.regime_ratio_on,
                "shot_donchian": params.donchian_lookback,
                "shot_impulse_lb": params.impulse_lookback,
                "shot_impulse_mult": params.impulse_atr_mult,
            }
        )
    else:
        row.update(
            {
                "range_risk": params.risk_per_trade_pct,
                "range_z": params.z_entry,
                "range_regime": params.regime_ratio_on,
                "range_rrcap": params.rr_cap,
            }
        )

    mc = m.get("montecarlo") or {}
    if isinstance(mc, dict):
        row.update(
            {
                "mc_p_target": float(mc.get("p_target_before_dd", 0.0) or 0.0),
                "mc_median_days": mc.get("median_days_to_target"),
                "mc_p_consistency_violation": float(mc.get("p_consistency_violation_given_target", 0.0) or 0.0),
            }
        )
    row["score"] = score(m)
    return row


def params_to_dict(params: ShotMomentumParams | RangeMeanReversionParams) -> dict:
    return asdict(params)


def _daily_returns_from_trades(*, ohlc_index, trades_df, initial_balance: float) -> np.ndarray:
    if len(ohlc_index) == 0:
        return np.array([], dtype=float)

    start_day = pd.to_datetime(ohlc_index.min(), utc=True).normalize()
    end_day = pd.to_datetime(ohlc_index.max(), utc=True).normalize()
    days = pd.date_range(start_day, end_day, freq="D", tz="UTC")

    daily_pnl = pd.Series(0.0, index=days)
    if trades_df is not None and not trades_df.empty:
        tmp = trades_df.copy()
        tmp["day"] = pd.to_datetime(tmp["exit_time"], utc=True).dt.normalize()
        g = tmp.groupby("day")["pnl"].sum()
        daily_pnl.loc[g.index] = g.values

    bal = float(initial_balance)
    rets: list[float] = []
    for pnl in daily_pnl.values:
        if bal <= 0:
            break
        r = float(pnl) / bal
        rets.append(r)
        bal += float(pnl)
    return np.array(rets, dtype=float)
