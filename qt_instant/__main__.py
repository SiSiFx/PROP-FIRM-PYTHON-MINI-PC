from __future__ import annotations

import argparse
import os
from dataclasses import asdict
from pathlib import Path
from time import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd

try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    load_dotenv = None

from .config import (
    EngineConfig,
    QTInstantRules,
    RangeMeanReversionParams,
    ShotMomentumParams,
    SymbolCosts,
)
from .data import infer_csv_path, load_ohlcv_csv, slice_time
from .engine import BacktestResult, run_backtest, write_outputs
from .montecarlo import simulate_daily_bootstrap
from .oanda import fetch_candles_to_dataframe, list_account_instruments, list_accounts
from .strategies import RangeMeanReversion, ShotMomentum
from .optimize_mp import trial_worker as _opt_trial_worker
from .optimize_mp import worker_init as _opt_worker_init


def _pip_size(symbol: str) -> float | None:
    s = (symbol or "").upper().replace("_", "")
    if len(s) != 6 or not s.isalpha():
        return None
    if s.endswith("JPY"):
        return 0.01
    return 0.0001


def _spread_from_args(*, symbol: str, spread: float, spread_pips: float | None) -> float:
    if spread_pips is None:
        return float(spread)
    ps = _pip_size(symbol)
    if ps is None:
        # Non-FX symbol: treat as absolute price units.
        return float(spread_pips)
    return float(spread_pips) * float(ps)


def _build_shot_from_args(args) -> ShotMomentum:
    base = ShotMomentumParams()
    params = ShotMomentumParams(
        atr_fast=base.atr_fast,
        atr_slow=base.atr_slow,
        regime_ratio_on=(args.shot_regime if getattr(args, "shot_regime", None) is not None else base.regime_ratio_on),
        donchian_lookback=(args.shot_donchian if getattr(args, "shot_donchian", None) is not None else base.donchian_lookback),
        impulse_lookback=(
            args.shot_impulse_lb
            if getattr(args, "shot_impulse_lb", None) is not None
            else getattr(args, "shot_impulse_lookback", None)
            if getattr(args, "shot_impulse_lookback", None) is not None
            else base.impulse_lookback
        ),
        impulse_atr_mult=(args.shot_impulse_mult if getattr(args, "shot_impulse_mult", None) is not None else base.impulse_atr_mult),
        stop_atr_mult=base.stop_atr_mult,
        rr_target=(args.shot_rr if getattr(args, "shot_rr", None) is not None else base.rr_target),
        risk_per_trade_pct=(args.shot_risk if getattr(args, "shot_risk", None) is not None else base.risk_per_trade_pct),
        max_trades_per_day=base.max_trades_per_day,
    )
    return ShotMomentum(params)


def _build_range_from_args(args) -> RangeMeanReversion:
    base = RangeMeanReversionParams()
    params = RangeMeanReversionParams(
        atr_fast=base.atr_fast,
        atr_slow=base.atr_slow,
        regime_ratio_on=(args.range_regime if getattr(args, "range_regime", None) is not None else base.regime_ratio_on),
        ma_slow=base.ma_slow,
        ma_tp=base.ma_tp,
        z_entry=(args.range_z if getattr(args, "range_z", None) is not None else base.z_entry),
        stop_atr_mult=base.stop_atr_mult,
        rr_cap=(args.range_rrcap if getattr(args, "range_rrcap", None) is not None else base.rr_cap),
        risk_per_trade_pct=(args.range_risk if getattr(args, "range_risk", None) is not None else base.risk_per_trade_pct),
        max_trades_per_day=base.max_trades_per_day,
    )
    return RangeMeanReversion(params)


def _iter_window_starts(index: pd.DatetimeIndex, step_days: int) -> list[pd.Timestamp]:
    if len(index) == 0:
        return []
    days = pd.to_datetime(index, utc=True).normalize().unique()
    days = sorted(days)
    return [pd.Timestamp(d) for i, d in enumerate(days) if i % max(1, int(step_days)) == 0]


def _daily_returns_from_trades(
    *,
    ohlc_index,
    trades_df,
    initial_balance: float,
) -> np.ndarray:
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
        r = pnl / bal
        rets.append(r)
        bal += pnl
    return np.array(rets, dtype=float)


def _augment_with_mc(
    *,
    result: BacktestResult,
    ohlc_index,
    n_sims: int,
    seed: int,
    max_days: int,
) -> BacktestResult:
    daily_returns = _daily_returns_from_trades(
        ohlc_index=ohlc_index, trades_df=result.trades, initial_balance=result.metrics["initial_balance"]
    )
    if len(daily_returns) == 0:
        return result

    summary = simulate_daily_bootstrap(
        daily_returns=daily_returns,
        rules=QTInstantRules(**result.metrics["rules"]) if "rules" in result.metrics else EngineConfig().rules,
        initial_balance=float(result.metrics["initial_balance"]),
        n_sims=n_sims,
        max_days=int(max_days),
        seed=seed,
    )

    metrics = dict(result.metrics)
    metrics["montecarlo"] = asdict(summary)
    report = result.report_md + "\n## Monte Carlo (bootstrap daily returns)\n" + "\n".join(
        [
            f"- n_sims: {summary.n_sims}",
            f"- P(target before DD): {summary.p_target_before_dd:.3f}",
            f"- median days to target: {summary.median_days_to_target}",
            f"- p25/p75 days: {summary.p25_days_to_target} / {summary.p75_days_to_target}",
            f"- P(daily loss breach): {summary.p_daily_loss_breach:.3f}",
            f"- P(consistency violation | target): {summary.p_consistency_violation_given_target:.3f}",
        ]
    )
    return BacktestResult(trades=result.trades, equity=result.equity, metrics=metrics, report_md=report)


def main(argv: list[str] | None = None) -> int:
    if load_dotenv is not None:
        load_dotenv()

    p = argparse.ArgumentParser(prog="python -m qt_instant")
    sub = p.add_subparsers(dest="cmd", required=True)

    run = sub.add_parser("run")
    run.add_argument("--data", required=True, help="Folder containing CSV OHLC files")
    run.add_argument("--symbol", required=True)
    run.add_argument("--tf", default="M5")
    run.add_argument("--strategy", choices=["shot", "range", "both"], default="shot")
    run.add_argument("--out", default="./out")
    run.add_argument("--start", default=None)
    run.add_argument("--end", default=None)
    run.add_argument("--initial-balance", type=float, default=10_000.0)
    run.add_argument("--spread", type=float, default=0.0)
    run.add_argument("--spread-pips", type=float, default=None, help="FX only: spread expressed in pips")
    run.add_argument("--slippage", type=float, default=0.0)
    run.add_argument("--commission-per-side", type=float, default=0.0)
    run.add_argument("--mc-sims", type=int, default=0)
    run.add_argument("--mc-max-days", type=int, default=60)
    run.add_argument("--seed", type=int, default=42)
    run.add_argument(
        "--daily-profit-cap",
        type=float,
        default=None,
        help="If set, stop opening new trades for the day after reaching this profit (e.g. 0.01 = +1%% of day-start equity)",
    )

    # Strategy parameter overrides (optional)
    run.add_argument("--shot-risk", type=float, default=None)
    run.add_argument("--shot-rr", type=float, default=None)
    run.add_argument("--shot-regime", type=float, default=None)
    run.add_argument("--shot-donchian", type=int, default=None)
    run.add_argument("--shot-impulse-lb", type=int, default=None)
    run.add_argument("--shot-impulse-mult", type=float, default=None)

    run.add_argument("--range-risk", type=float, default=None)
    run.add_argument("--range-z", type=float, default=None)
    run.add_argument("--range-regime", type=float, default=None)
    run.add_argument("--range-rrcap", type=float, default=None)

    fetch = sub.add_parser("fetch-oanda")
    fetch.add_argument("--instrument", required=True, help="OANDA instrument, e.g. EUR_USD")
    fetch.add_argument("--tf", required=True, help="OANDA granularity, e.g. M5")
    fetch.add_argument("--out", required=True, help="Output CSV path")
    fetch.add_argument("--start", default=None, help="RFC3339/ISO start, e.g. 2025-01-01T00:00:00Z")
    fetch.add_argument("--end", default=None, help="RFC3339/ISO end, e.g. 2025-02-01T00:00:00Z")
    fetch.add_argument("--days", type=int, default=None, help="If set, fetch last N days (UTC)")
    fetch.add_argument("--price", default="M", choices=["M", "B", "A"], help="Mid/Bid/Ask")

    lst = sub.add_parser("list-oanda-instruments")
    lst.add_argument("--account-id", default=None, help="Optional: explicit account id")
    lst.add_argument("--contains", default=None, help="Case-insensitive substring filter")

    scan = sub.add_parser("scan-oanda")
    scan.add_argument("--tf", default="M5")
    scan.add_argument("--days", type=int, default=90)
    scan.add_argument("--mode", choices=["shot", "range"], default="shot")
    scan.add_argument("--out", default="./out_scan")
    scan.add_argument("--start-index", type=int, default=0)
    scan.add_argument("--limit", type=int, default=None)
    scan.add_argument("--resume", action="store_true")
    scan.add_argument("--daily-profit-cap", type=float, default=None)

    scan.add_argument("--shot-risk", type=float, default=None)
    scan.add_argument("--shot-rr", type=float, default=None)
    scan.add_argument("--shot-regime", type=float, default=None)
    scan.add_argument("--shot-donchian", type=int, default=None)
    scan.add_argument("--shot-impulse-lb", type=int, default=None)
    scan.add_argument("--shot-impulse-mult", type=float, default=None)

    scan.add_argument("--range-risk", type=float, default=None)
    scan.add_argument("--range-z", type=float, default=None)
    scan.add_argument("--range-regime", type=float, default=None)
    scan.add_argument("--range-rrcap", type=float, default=None)

    opt = sub.add_parser("optimize")
    opt.add_argument("--data", required=True)
    opt.add_argument("--symbol", required=True)
    opt.add_argument("--tf", default="M5")
    opt.add_argument("--strategy", choices=["shot", "range"], required=True)
    opt.add_argument("--out", default="./out_opt")
    opt.add_argument("--trials", type=int, default=200)
    opt.add_argument("--seed", type=int, default=42)
    opt.add_argument("--mc-sims", type=int, default=10000)
    opt.add_argument("--mc-max-days", type=int, default=14)
    opt.add_argument("--daily-profit-cap", type=float, default=0.01)
    opt.add_argument("--spread", type=float, default=0.0)
    opt.add_argument("--spread-pips", type=float, default=None, help="FX only: spread expressed in pips")
    opt.add_argument("--slippage", type=float, default=0.0)
    opt.add_argument("--commission-per-side", type=float, default=0.0)
    opt.add_argument(
        "--jobs",
        type=int,
        default=0,
        help="Number of worker processes for optimization. 0 = auto (75% of CPU cores)",
    )

    sim = sub.add_parser("simulate-duo")
    sim.add_argument("--data", required=True)
    sim.add_argument("--tf", default="M5")
    sim.add_argument("--horizon-days", type=int, default=14)
    sim.add_argument("--step-days", type=int, default=1)
    sim.add_argument("--out", default="./out_sim")
    sim.add_argument("--daily-profit-cap", type=float, default=0.01)

    # Costs: allow per-leg overrides (A/B). If only the global is provided, it will be used for both.
    sim.add_argument("--spread", type=float, default=0.0)
    sim.add_argument("--spread-pips", type=float, default=None, help="FX only: spread expressed in pips")
    sim.add_argument("--slippage", type=float, default=0.0)
    sim.add_argument("--commission-per-side", type=float, default=0.0)

    sim.add_argument("--a-spread", type=float, default=None)
    sim.add_argument("--a-spread-pips", type=float, default=None)
    sim.add_argument("--a-slippage", type=float, default=None)
    sim.add_argument("--a-commission-per-side", type=float, default=None)

    sim.add_argument("--b-spread", type=float, default=None)
    sim.add_argument("--b-spread-pips", type=float, default=None)
    sim.add_argument("--b-slippage", type=float, default=None)
    sim.add_argument("--b-commission-per-side", type=float, default=None)

    sim.add_argument("--a-symbol", required=True)
    sim.add_argument("--a-strategy", choices=["shot", "range"], default="shot")
    sim.add_argument("--b-symbol", required=True)
    sim.add_argument("--b-strategy", choices=["shot", "range"], default="range")

    sim.add_argument("--a-shot-risk", type=float, default=None)
    sim.add_argument("--a-shot-rr", type=float, default=None)
    sim.add_argument("--a-shot-regime", type=float, default=None)
    sim.add_argument("--a-shot-donchian", type=int, default=None)
    sim.add_argument("--a-shot-impulse-lb", type=int, default=None)
    sim.add_argument("--a-shot-impulse-mult", type=float, default=None)

    sim.add_argument("--a-range-risk", type=float, default=None)
    sim.add_argument("--a-range-z", type=float, default=None)
    sim.add_argument("--a-range-regime", type=float, default=None)
    sim.add_argument("--a-range-rrcap", type=float, default=None)

    sim.add_argument("--b-shot-risk", type=float, default=None)
    sim.add_argument("--b-shot-rr", type=float, default=None)
    sim.add_argument("--b-shot-regime", type=float, default=None)
    sim.add_argument("--b-shot-donchian", type=int, default=None)
    sim.add_argument("--b-shot-impulse-lb", type=int, default=None)
    sim.add_argument("--b-shot-impulse-mult", type=float, default=None)

    sim.add_argument("--b-range-risk", type=float, default=None)
    sim.add_argument("--b-range-z", type=float, default=None)
    sim.add_argument("--b-range-regime", type=float, default=None)
    sim.add_argument("--b-range-rrcap", type=float, default=None)

    args = p.parse_args(argv)

    if args.cmd == "run":
        csv_path = infer_csv_path(args.data, args.symbol, args.tf)
        o = load_ohlcv_csv(csv_path, symbol=args.symbol, timeframe=args.tf)
        df = slice_time(o.df, args.start, args.end)

        costs = SymbolCosts(
            spread=_spread_from_args(symbol=args.symbol, spread=args.spread, spread_pips=args.spread_pips),
            slippage=args.slippage,
            commission_per_side=args.commission_per_side,
        )
        engine_cfg = EngineConfig(initial_balance=float(args.initial_balance), daily_profit_cap_pct=args.daily_profit_cap)

        out_root = Path(args.out)

        def run_one(which: str) -> None:
            if which == "shot":
                strat = _build_shot_from_args(args)
                feats = strat.prepare(df)
            else:
                strat = _build_range_from_args(args)
                feats = strat.prepare(df)

            res = run_backtest(
                df,
                symbol=args.symbol,
                timeframe=args.tf,
                strategy=strat,
                features=feats,
                engine_cfg=engine_cfg,
                costs=costs,
            )

            if args.mc_sims and args.mc_sims > 0:
                res = _augment_with_mc(
                    result=res,
                    ohlc_index=df.index,
                    n_sims=int(args.mc_sims),
                    seed=int(args.seed),
                    max_days=int(args.mc_max_days),
                )

            out_dir = out_root if args.strategy != "both" else (out_root / which)
            write_outputs(res, out_dir)

        if args.strategy == "both":
            run_one("shot")
            run_one("range")
        else:
            run_one(args.strategy)

        return 0

    if args.cmd == "fetch-oanda":
        from datetime import datetime, timezone, timedelta

        if args.days is not None:
            end = datetime.now(timezone.utc)
            start = end - timedelta(days=int(args.days))
        else:
            if not args.start or not args.end:
                raise SystemExit("Provide --days N OR both --start and --end")
            start = pd.to_datetime(args.start, utc=True).to_pydatetime()
            end = pd.to_datetime(args.end, utc=True).to_pydatetime()

        df = fetch_candles_to_dataframe(
            instrument=args.instrument,
            granularity=args.tf,
            start=start,
            end=end,
            price=args.price,
        )
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(out, index=False)
        return 0

    if args.cmd == "list-oanda-instruments":
        account_id = args.account_id
        if not account_id:
            accts = list_accounts()
            if not accts:
                raise SystemExit("No OANDA accounts returned")
            account_id = str(accts[0].get("id"))

        instruments = list_account_instruments(str(account_id))
        contains = (args.contains or "").strip().lower() or None

        names: list[str] = []
        for inst in instruments:
            name = str(inst.get("name", ""))
            if not name:
                continue
            if contains and contains not in name.lower():
                continue
            names.append(name)

        names = sorted(set(names))
        for n in names:
            print(n)
        print(f"TOTAL: {len(names)}")
        return 0

    if args.cmd == "scan-oanda":
        from datetime import datetime, timezone, timedelta

        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        results_path = out_dir / f"scan_{args.mode.lower()}_{args.tf.upper()}_{int(args.days)}d.csv"

        account_id = None
        accts = list_accounts()
        if not accts:
            raise SystemExit("No OANDA accounts returned")
        account_id = str(accts[0].get("id"))
        instruments = list_account_instruments(account_id)
        names = sorted({str(i.get("name")) for i in instruments if i.get("name")})

        start_i = int(args.start_index)
        end_i = len(names) if args.limit is None else min(len(names), start_i + int(args.limit))
        names = names[start_i:end_i]

        done: set[str] = set()
        if args.resume and results_path.exists():
            try:
                prev = pd.read_csv(results_path)
                if "instrument" in prev.columns:
                    done = set(prev["instrument"].astype(str).tolist())
            except Exception:
                done = set()

        rows: list[dict[str, object]] = []
        t0 = time()
        end = datetime.now(timezone.utc)
        start = end - timedelta(days=int(args.days))

        def _build_shot():
            return _build_shot_from_args(args)

        def _build_range():
            return _build_range_from_args(args)

        engine_cfg = EngineConfig(initial_balance=10_000.0, daily_profit_cap_pct=args.daily_profit_cap)
        costs = SymbolCosts()

        for k, inst in enumerate(names, start=1):
            if inst in done:
                continue

            symbol = inst.replace("_", "")
            try:
                candles = fetch_candles_to_dataframe(
                    instrument=inst,
                    granularity=args.tf,
                    start=start,
                    end=end,
                    price="M",
                )
                if candles.empty:
                    raise RuntimeError("no candles")

                tmp = candles.copy()
                tmp["timestamp"] = pd.to_datetime(tmp["timestamp"], utc=True)
                ohlc = tmp.rename(columns={"timestamp": "time"}).set_index("time")
                ohlc = ohlc[["open", "high", "low", "close", "volume"]].astype(float)

                if args.mode == "shot":
                    strat = _build_shot()
                else:
                    strat = _build_range()
                feats = strat.prepare(ohlc)

                res = run_backtest(
                    ohlc,
                    symbol=symbol,
                    timeframe=args.tf,
                    strategy=strat,
                    features=feats,
                    engine_cfg=engine_cfg,
                    costs=costs,
                )
                m = res.metrics

                row = {
                    "instrument": inst,
                    "symbol": symbol,
                    "mode": args.mode,
                    "tf": args.tf,
                    "days": int(args.days),
                    "n_bars": int(len(ohlc)),
                    "payout_eligible": bool(m.get("payout_eligible")),
                    "profit_pct_at_check": float(m.get("profit_pct_at_check")),
                    "days_to_hit_5pct": m.get("days_to_hit_5pct"),
                    "total_loss_breached": bool(m.get("total_loss", {}).get("breached")),
                    "daily_loss_breached": bool(m.get("daily_loss", {}).get("breached")),
                    "max_total_drawdown_pct": float(m.get("max_total_drawdown_pct")),
                    "max_daily_drawdown_pct": float(m.get("max_daily_drawdown_pct")),
                    "consistency_pass": bool(m.get("consistency_pass")),
                    "trading_days": int(m.get("trading_days")),
                    "error": "",
                }
            except Exception as e:
                row = {
                    "instrument": inst,
                    "symbol": symbol,
                    "mode": args.mode,
                    "tf": args.tf,
                    "days": int(args.days),
                    "n_bars": 0,
                    "payout_eligible": False,
                    "profit_pct_at_check": float("nan"),
                    "days_to_hit_5pct": None,
                    "total_loss_breached": False,
                    "daily_loss_breached": False,
                    "max_total_drawdown_pct": float("nan"),
                    "max_daily_drawdown_pct": float("nan"),
                    "consistency_pass": False,
                    "trading_days": 0,
                    "error": str(e)[:300],
                }

            rows.append(row)
            pd.DataFrame([row]).to_csv(
                results_path,
                mode="a",
                index=False,
                header=not results_path.exists() or results_path.stat().st_size == 0,
            )

            if k % 5 == 0:
                elapsed = time() - t0
                print(f"{k}/{len(names)} done in {elapsed:.1f}s")

        print(str(results_path))
        return 0

    if args.cmd == "optimize":
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        out_csv = out_dir / f"opt_{args.strategy}_{args.symbol}_{args.tf}.csv"

        csv_path = infer_csv_path(args.data, args.symbol, args.tf)
        df: pd.DataFrame | None = None

        rng = np.random.default_rng(int(args.seed))

        def _score(metrics: dict) -> float:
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

            score = 1000.0 * payout
            score += 200.0 * cons_pass
            score += 300.0 * p
            score -= 5.0 * days_hit
            score -= 2.0 * med
            score -= 600.0 * p_cons
            score -= 500.0 * total_breach
            score -= 200.0 * daily_breach
            return float(score)

        def _sample_shot() -> ShotMomentumParams:
            base = ShotMomentumParams()
            return ShotMomentumParams(
                atr_fast=base.atr_fast,
                atr_slow=base.atr_slow,
                regime_ratio_on=float(rng.choice([1.25, 1.3, 1.35, 1.4, 1.45, 1.5, 1.6])),
                donchian_lookback=int(rng.choice([20, 30, 40, 55])),
                impulse_lookback=int(rng.choice([10, 20, 30])),
                impulse_atr_mult=float(rng.choice([1.25, 1.5, 1.75, 2.0])),
                stop_atr_mult=base.stop_atr_mult,
                rr_target=float(rng.choice([1.8, 2.0, 2.25, 2.5, 2.75, 3.0])),
                risk_per_trade_pct=float(rng.choice([0.001, 0.002, 0.003, 0.004, 0.005, 0.006, 0.007, 0.008, 0.009])),
                max_trades_per_day=base.max_trades_per_day,
            )

        def _sample_range() -> RangeMeanReversionParams:
            base = RangeMeanReversionParams()
            return RangeMeanReversionParams(
                atr_fast=base.atr_fast,
                atr_slow=base.atr_slow,
                regime_ratio_on=float(rng.choice([1.05, 1.08, 1.10, 1.12])),
                ma_slow=base.ma_slow,
                ma_tp=base.ma_tp,
                z_entry=float(rng.choice([1.6, 1.8, 2.0, 2.2, 2.4])),
                stop_atr_mult=base.stop_atr_mult,
                rr_cap=float(rng.choice([1.1, 1.25, 1.4])),
                risk_per_trade_pct=float(rng.choice([0.002, 0.003, 0.004, 0.005])),
                max_trades_per_day=base.max_trades_per_day,
            )

        cpu = os.cpu_count() or 1
        jobs = int(getattr(args, "jobs", 0) or 0)
        if jobs <= 0:
            jobs = max(1, int(cpu * 0.75))
        jobs = min(jobs, cpu)

        payloads: list[dict[str, object]] = []
        for k in range(int(args.trials)):
            if args.strategy == "shot":
                params = _sample_shot()
            else:
                params = _sample_range()
            payloads.append(
                {
                    "trial": k,
                    "strategy": args.strategy,
                    "symbol": args.symbol,
                    "tf": args.tf,
                    "daily_profit_cap": float(args.daily_profit_cap),
                    "mc_sims": int(args.mc_sims),
                    "mc_max_days": int(args.mc_max_days),
                    "seed": int(args.seed) + k,
                    "params": asdict(params),
                }
            )

        # If jobs==1, keep a fast in-process path (no multiprocess overhead)
        if jobs == 1:
            _opt_worker_init(
                str(csv_path),
                str(args.symbol),
                str(args.tf),
                _spread_from_args(symbol=args.symbol, spread=args.spread, spread_pips=args.spread_pips),
                float(args.slippage),
                float(args.commission_per_side),
            )
            rows: list[dict[str, object]] = []
            for payload in payloads:
                row = _opt_trial_worker(payload)
                rows.append(row)
                pd.DataFrame([row]).to_csv(
                    out_csv,
                    mode="a",
                    index=False,
                    header=not out_csv.exists() or out_csv.stat().st_size == 0,
                )
        else:
            # Multiprocessing: each worker loads the CSV once via initializer
            rows = []
            with ProcessPoolExecutor(
                max_workers=jobs,
                initializer=_opt_worker_init,
                initargs=(
                    str(csv_path),
                    str(args.symbol),
                    str(args.tf),
                    _spread_from_args(symbol=args.symbol, spread=args.spread, spread_pips=args.spread_pips),
                    float(args.slippage),
                    float(args.commission_per_side),
                ),
            ) as ex:
                futs = [ex.submit(_opt_trial_worker, payload) for payload in payloads]
                for fut in as_completed(futs):
                    row = fut.result()
                    rows.append(row)
                    pd.DataFrame([row]).to_csv(
                        out_csv,
                        mode="a",
                        index=False,
                        header=not out_csv.exists() or out_csv.stat().st_size == 0,
                    )

        df_out = pd.read_csv(out_csv)
        df_out = df_out.sort_values("score", ascending=False)
        print(str(out_csv))
        print(df_out.head(10).to_string(index=False))
        return 0

    if args.cmd == "simulate-duo":
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        out_csv = out_dir / f"sim_duo_{args.a_symbol}_{args.b_symbol}_{args.tf}_{int(args.horizon_days)}d.csv"

        def load_symbol(sym: str) -> pd.DataFrame:
            pth = infer_csv_path(args.data, sym, args.tf)
            o = load_ohlcv_csv(pth, symbol=sym, timeframe=args.tf)
            return o.df

        df_a = load_symbol(args.a_symbol)
        df_b = load_symbol(args.b_symbol)

        horizon = pd.Timedelta(days=int(args.horizon_days))

        a_start = pd.to_datetime(df_a.index.min(), utc=True).normalize()
        a_end = pd.to_datetime(df_a.index.max(), utc=True).normalize()
        b_start = pd.to_datetime(df_b.index.min(), utc=True).normalize()
        b_end = pd.to_datetime(df_b.index.max(), utc=True).normalize()

        overlap_start = max(a_start, b_start)
        overlap_end = min(a_end, b_end)
        latest_start = overlap_end - horizon
        if latest_start < overlap_start:
            raise SystemExit("Not enough overlapping calendar days between A and B datasets for the requested horizon")

        starts = list(pd.date_range(overlap_start, latest_start, freq=f"{int(args.step_days)}D", tz="UTC"))

        # Build per-leg args proxy
        class _P:
            pass

        def build_strategy(which: str, strat_name: str):
            p = _P()
            if which == "a":
                p.shot_risk = args.a_shot_risk
                p.shot_rr = args.a_shot_rr
                p.shot_regime = args.a_shot_regime
                p.shot_donchian = args.a_shot_donchian
                p.shot_impulse_lb = args.a_shot_impulse_lb
                p.shot_impulse_mult = args.a_shot_impulse_mult

                p.range_risk = args.a_range_risk
                p.range_z = args.a_range_z
                p.range_regime = args.a_range_regime
                p.range_rrcap = args.a_range_rrcap
            else:
                p.shot_risk = args.b_shot_risk
                p.shot_rr = args.b_shot_rr
                p.shot_regime = args.b_shot_regime
                p.shot_donchian = args.b_shot_donchian
                p.shot_impulse_lb = args.b_shot_impulse_lb
                p.shot_impulse_mult = args.b_shot_impulse_mult

                p.range_risk = args.b_range_risk
                p.range_z = args.b_range_z
                p.range_regime = args.b_range_regime
                p.range_rrcap = args.b_range_rrcap

            if strat_name == "shot":
                return _build_shot_from_args(p)
            return _build_range_from_args(p)

        strat_a = build_strategy("a", args.a_strategy)
        strat_b = build_strategy("b", args.b_strategy)

        cfg = EngineConfig(initial_balance=10_000.0, daily_profit_cap_pct=args.daily_profit_cap)
        a_spread = _spread_from_args(
            symbol=args.a_symbol,
            spread=float(args.a_spread) if args.a_spread is not None else float(args.spread),
            spread_pips=args.a_spread_pips if args.a_spread_pips is not None else args.spread_pips,
        )
        b_spread = _spread_from_args(
            symbol=args.b_symbol,
            spread=float(args.b_spread) if args.b_spread is not None else float(args.spread),
            spread_pips=args.b_spread_pips if args.b_spread_pips is not None else args.spread_pips,
        )

        costs_a = SymbolCosts(
            spread=a_spread,
            slippage=float(args.a_slippage) if args.a_slippage is not None else float(args.slippage),
            commission_per_side=float(args.a_commission_per_side)
            if args.a_commission_per_side is not None
            else float(args.commission_per_side),
        )
        costs_b = SymbolCosts(
            spread=b_spread,
            slippage=float(args.b_slippage) if args.b_slippage is not None else float(args.slippage),
            commission_per_side=float(args.b_commission_per_side)
            if args.b_commission_per_side is not None
            else float(args.commission_per_side),
        )

        rows: list[dict[str, object]] = []
        for s in starts:
            e = pd.to_datetime(s, utc=True) + horizon
            win_a = df_a[(df_a.index >= s) & (df_a.index < e)]
            win_b = df_b[(df_b.index >= s) & (df_b.index < e)]
            if len(win_a) < 50 or len(win_b) < 50:
                continue

            res_a = run_backtest(
                win_a,
                symbol=args.a_symbol,
                timeframe=args.tf,
                strategy=strat_a,
                features=strat_a.prepare(win_a),
                engine_cfg=cfg,
                costs=costs_a,
            )
            res_b = run_backtest(
                win_b,
                symbol=args.b_symbol,
                timeframe=args.tf,
                strategy=strat_b,
                features=strat_b.prepare(win_b),
                engine_cfg=cfg,
                costs=costs_b,
            )

            m_a = res_a.metrics
            m_b = res_b.metrics
            ok_a = bool(m_a.get("payout_eligible"))
            ok_b = bool(m_b.get("payout_eligible"))
            rows.append(
                {
                    "start": str(pd.to_datetime(s, utc=True)),
                    "a_ok": ok_a,
                    "b_ok": ok_b,
                    "either_ok": bool(ok_a or ok_b),
                    "a_days_to_hit": m_a.get("days_to_hit_5pct"),
                    "b_days_to_hit": m_b.get("days_to_hit_5pct"),
                    "a_profit_pct": float(m_a.get("profit_pct_at_check")),
                    "b_profit_pct": float(m_b.get("profit_pct_at_check")),
                    "a_total_breach": bool(m_a.get("total_loss", {}).get("breached")),
                    "b_total_breach": bool(m_b.get("total_loss", {}).get("breached")),
                }
            )

        df_out = pd.DataFrame(rows)
        df_out.to_csv(out_csv, index=False)

        if df_out.empty:
            print(str(out_csv))
            print("No windows produced")
            return 0

        p_a = float(df_out["a_ok"].mean())
        p_b = float(df_out["b_ok"].mean())
        p_e = float(df_out["either_ok"].mean())
        print(str(out_csv))
        print(f"windows={len(df_out)}")
        print(f"P(A payout within horizon)={p_a:.3f}")
        print(f"P(B payout within horizon)={p_b:.3f}")
        print(f"P(Either payout within horizon)={p_e:.3f}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
