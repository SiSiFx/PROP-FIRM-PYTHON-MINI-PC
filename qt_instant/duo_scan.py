from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from typing import Iterable

import numpy as np
import pandas as pd

from .config import EngineConfig, SymbolCosts
from .data import infer_csv_path, load_ohlcv_csv
from .engine import run_backtest
from .__main__ import _build_range_from_args, _build_shot_from_args


@dataclass
class _Args:
    # shot
    shot_risk: float | None = None
    shot_rr: float | None = None
    shot_regime: float | None = None
    shot_donchian: int | None = None
    shot_impulse_lb: int | None = None
    shot_impulse_mult: float | None = None

    # range
    range_risk: float | None = None
    range_z: float | None = None
    range_regime: float | None = None
    range_rrcap: float | None = None


def _load(data_dir: str, symbol: str, tf: str) -> pd.DataFrame:
    pth = infer_csv_path(data_dir, symbol, tf)
    return load_ohlcv_csv(pth, symbol=symbol, timeframe=tf).df


def _simulate(
    *,
    df_a: pd.DataFrame,
    df_b: pd.DataFrame,
    tf: str,
    symbol_a: str,
    symbol_b: str,
    strat_a,
    strat_b,
    cfg: EngineConfig,
    costs_a: SymbolCosts,
    costs_b: SymbolCosts,
    horizon_days: int,
    step_days: int,
) -> dict[str, float] | None:
    horizon = pd.Timedelta(days=int(horizon_days))

    a_start = pd.to_datetime(df_a.index.min(), utc=True).normalize()
    a_end = pd.to_datetime(df_a.index.max(), utc=True).normalize()
    b_start = pd.to_datetime(df_b.index.min(), utc=True).normalize()
    b_end = pd.to_datetime(df_b.index.max(), utc=True).normalize()

    overlap_start = max(a_start, b_start)
    overlap_end = min(a_end, b_end)
    latest_start = overlap_end - horizon
    if latest_start < overlap_start:
        return None

    starts = list(pd.date_range(overlap_start, latest_start, freq=f"{int(step_days)}D", tz="UTC"))
    if not starts:
        return None

    rows: list[tuple[int, int]] = []
    for s in starts:
        e = s + horizon
        win_a = df_a[(df_a.index >= s) & (df_a.index < e)]
        win_b = df_b[(df_b.index >= s) & (df_b.index < e)]
        if len(win_a) < 50 or len(win_b) < 50:
            continue

        res_a = run_backtest(
            win_a,
            symbol=symbol_a,
            timeframe=tf,
            strategy=strat_a,
            features=strat_a.prepare(win_a),
            engine_cfg=cfg,
            costs=costs_a,
        )
        res_b = run_backtest(
            win_b,
            symbol=symbol_b,
            timeframe=tf,
            strategy=strat_b,
            features=strat_b.prepare(win_b),
            engine_cfg=cfg,
            costs=costs_b,
        )

        ok_a = int(bool(res_a.metrics.get("payout_eligible")))
        ok_b = int(bool(res_b.metrics.get("payout_eligible")))
        rows.append((ok_a, ok_b))

    if not rows:
        return None

    arr = np.array(rows, dtype=int)
    p_a = float(arr[:, 0].mean())
    p_b = float(arr[:, 1].mean())
    p_e = float(((arr[:, 0] + arr[:, 1]) > 0).mean())
    return {"windows": float(len(rows)), "p_a": p_a, "p_b": p_b, "p_either": p_e}


def _iter_pairs(arg: str) -> Iterable[str]:
    for part in (arg or "").split(","):
        s = part.strip()
        if s:
            yield s


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m qt_instant.duo_scan")
    p.add_argument("--data", required=True)
    p.add_argument("--tf", default="M5")
    p.add_argument("--a-symbol", required=True)
    p.add_argument("--b-symbols", required=True, help="Comma-separated symbols, e.g. EURUSD,EURCHF,GBPCHF")
    p.add_argument("--horizon-days", type=int, default=14)
    p.add_argument("--step-days", type=int, default=1)
    p.add_argument("--daily-profit-cap", type=float, default=0.0125)

    # costs
    p.add_argument("--a-spread", type=float, required=True)
    p.add_argument("--b-spread", type=float, required=True)
    p.add_argument("--commission-per-side", type=float, default=2.0)

    # fixed: A shot params
    p.add_argument("--a-shot-risk", type=float, required=True)
    p.add_argument("--a-shot-rr", type=float, required=True)
    p.add_argument("--a-shot-regime", type=float, required=True)
    p.add_argument("--a-shot-donchian", type=int, required=True)
    p.add_argument("--a-shot-impulse-lb", type=int, required=True)
    p.add_argument("--a-shot-impulse-mult", type=float, required=True)

    # fixed: B range params
    p.add_argument("--b-range-risk", type=float, required=True)
    p.add_argument("--b-range-z", type=float, required=True)
    p.add_argument("--b-range-regime", type=float, required=True)
    p.add_argument("--b-range-rrcap", type=float, required=True)

    args = p.parse_args(argv)

    df_a = _load(args.data, args.a_symbol, args.tf)

    a_args = _Args(
        shot_risk=args.a_shot_risk,
        shot_rr=args.a_shot_rr,
        shot_regime=args.a_shot_regime,
        shot_donchian=args.a_shot_donchian,
        shot_impulse_lb=args.a_shot_impulse_lb,
        shot_impulse_mult=args.a_shot_impulse_mult,
    )
    strat_a = _build_shot_from_args(a_args)

    b_args = _Args(
        range_risk=args.b_range_risk,
        range_z=args.b_range_z,
        range_regime=args.b_range_regime,
        range_rrcap=args.b_range_rrcap,
    )
    strat_b = _build_range_from_args(b_args)

    cfg = EngineConfig(initial_balance=10_000.0, daily_profit_cap_pct=args.daily_profit_cap)
    costs_a = SymbolCosts(spread=args.a_spread, slippage=0.0, commission_per_side=args.commission_per_side)
    costs_b = SymbolCosts(spread=args.b_spread, slippage=0.0, commission_per_side=args.commission_per_side)

    rows = []
    for sym_b in _iter_pairs(args.b_symbols):
        df_b = _load(args.data, sym_b, args.tf)
        r = _simulate(
            df_a=df_a,
            df_b=df_b,
            tf=args.tf,
            symbol_a=args.a_symbol,
            symbol_b=sym_b,
            strat_a=strat_a,
            strat_b=strat_b,
            cfg=cfg,
            costs_a=costs_a,
            costs_b=costs_b,
            horizon_days=args.horizon_days,
            step_days=args.step_days,
        )
        if r is None:
            continue
        rows.append({"b_symbol": sym_b, **r})

    if not rows:
        print("No results")
        return 0

    df = pd.DataFrame(rows).sort_values("p_either", ascending=False)
    print(df.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
