from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

import json

import pandas as pd

from .config import EngineConfig, SymbolCosts
from .metrics import compute_qt_instant_metrics


class Side(str, Enum):
    LONG = "long"
    SHORT = "short"


@dataclass
class Position:
    side: Side
    qty: float
    entry_time: pd.Timestamp
    entry_ref_price: float
    entry_fill_price: float
    stop_price: float
    take_profit_price: float
    risk_amount: float
    strategy: str
    symbol: str


@dataclass(frozen=True)
class BacktestResult:
    trades: pd.DataFrame
    equity: pd.DataFrame
    metrics: dict[str, Any]
    report_md: str


def _entry_fill(open_price: float, side: Side, costs: SymbolCosts) -> float:
    if side == Side.LONG:
        return open_price + costs.spread / 2 + costs.slippage
    return open_price - costs.spread / 2 - costs.slippage


def _exit_fill(level_price: float, side: Side, costs: SymbolCosts) -> float:
    if side == Side.LONG:
        return level_price - costs.spread / 2 - costs.slippage
    return level_price + costs.spread / 2 + costs.slippage


def _pnl(side: Side, entry: float, exit_: float, qty: float) -> float:
    if side == Side.LONG:
        return (exit_ - entry) * qty
    return (entry - exit_) * qty


def run_backtest(
    ohlc: pd.DataFrame,
    *,
    symbol: str,
    timeframe: str,
    strategy: Any,
    features: Any,
    engine_cfg: EngineConfig,
    costs: SymbolCosts,
) -> BacktestResult:
    df = ohlc.copy()
    if len(df) < 3:
        raise ValueError("Not enough bars")

    equity = float(engine_cfg.initial_balance)
    initial_balance = float(engine_cfg.initial_balance)
    total_floor = initial_balance * (1 - engine_cfg.rules.total_loss_max_pct)
    target_balance = initial_balance * (1 + engine_cfg.rules.profit_target_pct)

    pos: Position | None = None
    trades_out: list[dict[str, Any]] = []
    equity_events: list[dict[str, Any]] = [
        {"time": df.index[0], "equity": equity, "event": "start"}
    ]

    trades_today = 0
    daily_start_equity = equity
    current_day = df.index[0].date()

    target_hit_time: pd.Timestamp | None = None


    strategy_name = str(getattr(strategy, "name"))

    for i in range(len(df) - 1):
        t = df.index[i]
        bar = df.iloc[i]
        next_open = float(df.iloc[i + 1]["open"])

        day = t.date()
        if day != current_day:
            current_day = day
            trades_today = 0
            daily_start_equity = equity

        daily_floor = daily_start_equity * (1 - engine_cfg.rules.daily_loss_max_pct)
        daily_profit_cap = None
        if engine_cfg.daily_profit_cap_pct is not None:
            daily_profit_cap = daily_start_equity * float(engine_cfg.daily_profit_cap_pct)

        if pos is not None:
            hi = float(bar["high"])
            lo = float(bar["low"])

            exit_reason = None
            exit_level = None

            if pos.side == Side.LONG:
                sl_hit = lo <= pos.stop_price
                tp_hit = hi >= pos.take_profit_price
                if sl_hit and tp_hit:
                    exit_reason = "sl_tp_same_bar"
                    exit_level = pos.stop_price
                elif sl_hit:
                    exit_reason = "stop"
                    exit_level = pos.stop_price
                elif tp_hit:
                    exit_reason = "take_profit"
                    exit_level = pos.take_profit_price
            else:
                sl_hit = hi >= pos.stop_price
                tp_hit = lo <= pos.take_profit_price
                if sl_hit and tp_hit:
                    exit_reason = "sl_tp_same_bar"
                    exit_level = pos.stop_price
                elif sl_hit:
                    exit_reason = "stop"
                    exit_level = pos.stop_price
                elif tp_hit:
                    exit_reason = "take_profit"
                    exit_level = pos.take_profit_price

            if exit_reason is not None and exit_level is not None:
                exit_fill = _exit_fill(float(exit_level), pos.side, costs)
                gross = _pnl(pos.side, pos.entry_fill_price, exit_fill, pos.qty)
                net = gross - (2 * costs.commission_per_side * pos.qty)

                equity += net
                equity_events.append(
                    {"time": t, "equity": equity, "event": f"exit:{exit_reason}"}
                )

                trades_out.append(
                    {
                        "strategy": pos.strategy,
                        "symbol": pos.symbol,
                        "timeframe": timeframe,
                        "side": pos.side.value,
                        "entry_time": pos.entry_time,
                        "exit_time": t,
                        "entry_price": pos.entry_fill_price,
                        "exit_price": exit_fill,
                        "qty": pos.qty,
                        "stop_price": pos.stop_price,
                        "take_profit_price": pos.take_profit_price,
                        "risk_amount": pos.risk_amount,
                        "pnl": net,
                        "pnl_pct": net / initial_balance,
                        "r_mult": (net / pos.risk_amount) if pos.risk_amount > 0 else None,
                        "exit_reason": exit_reason,
                        "equity_after": equity,
                    }
                )
                pos = None

                if equity <= total_floor:
                    break
                if equity <= daily_floor:
                    break

                if target_hit_time is None and equity >= target_balance:
                    target_hit_time = t

        if pos is None:
            if daily_profit_cap is not None:
                if (equity - daily_start_equity) >= daily_profit_cap:
                    continue

            if hasattr(strategy.params, "max_trades_per_day") and strategy.params.max_trades_per_day is not None:
                if trades_today >= int(strategy.params.max_trades_per_day):
                    continue

            want_long = bool(getattr(features, "signal_long").iloc[i])
            want_short = bool(getattr(features, "signal_short").iloc[i])
            if not want_long and not want_short:
                continue

            side = Side.LONG if want_long else Side.SHORT

            stop_dist = float(getattr(features, "stop_dist").iloc[i])
            if not (stop_dist > 0):
                continue

            entry_ref = next_open
            entry_fill = _entry_fill(entry_ref, side, costs)

            max_loss_today = equity - daily_floor
            max_loss_total = equity - total_floor

            risk_pct = float(getattr(strategy, "risk_per_trade_pct"))
            if engine_cfg.rules.max_risk_per_trade_pct is not None:
                if risk_pct > float(engine_cfg.rules.max_risk_per_trade_pct):
                    equity_events.append({"time": t, "equity": equity, "event": "breach:max_risk"})
                    break

            risk_amount = equity * risk_pct
            risk_amount = min(risk_amount, max_loss_today, max_loss_total)
            if not (risk_amount > 0):
                continue

            per_unit_cost = float(costs.spread) + 2.0 * float(costs.slippage)
            commission_per_unit = 2.0 * float(costs.commission_per_side)
            effective_stop = stop_dist + per_unit_cost + commission_per_unit

            qty = risk_amount / effective_stop
            
            # INSTANT FUNDING CAP
            if hasattr(strategy.params, "max_lots") and strategy.params.max_lots is not None:
                if qty > strategy.params.max_lots:
                    qty = strategy.params.max_lots

            if not (qty > 0):
                continue

            if side == Side.LONG:
                stop_price = entry_ref - stop_dist
            else:
                stop_price = entry_ref + stop_dist

            tp_price = None
            if strategy_name == "shot":
                rr_target = float(getattr(getattr(strategy, "params"), "rr_target"))
                tp_dist = stop_dist * float(rr_target)
                tp_price = entry_ref + tp_dist if side == Side.LONG else entry_ref - tp_dist
            elif strategy_name == "range":
                rr_cap = float(getattr(getattr(strategy, "params"), "rr_cap"))
                tp_ref = float(getattr(features, "tp_ref").iloc[i])
                desired = tp_ref
                desired_dist = abs(desired - entry_ref)
                cap_dist = stop_dist * float(rr_cap)
                use_dist = min(desired_dist, cap_dist)
                if side == Side.LONG:
                    tp_price = entry_ref + use_dist
                else:
                    tp_price = entry_ref - use_dist
            else:
                raise ValueError(f"Unknown strategy: {strategy_name}")

            if tp_price is None:
                continue

            pos = Position(
                side=side,
                qty=qty,
                entry_time=df.index[i + 1],
                entry_ref_price=entry_ref,
                entry_fill_price=entry_fill,
                stop_price=float(stop_price),
                take_profit_price=float(tp_price),
                risk_amount=float(risk_amount),
                strategy=strategy_name,
                symbol=symbol,
            )
            trades_today += 1
            equity_events.append(
                {"time": df.index[i + 1], "equity": equity, "event": "entry"}
            )

    trades_df = pd.DataFrame(trades_out)
    equity_df = pd.DataFrame(equity_events).sort_values("time")
    if not equity_df.empty:
        equity_df = equity_df.drop_duplicates(subset=["time", "event"], keep="last")

    metrics, report_md = compute_qt_instant_metrics(
        ohlc_index=df.index,
        initial_balance=initial_balance,
        rules=engine_cfg.rules,
        trades=trades_df,
        equity=equity_df,
        target_hit_time=target_hit_time,
        symbol=symbol,
        timeframe=timeframe,
        strategy=strategy_name,
    )

    return BacktestResult(trades=trades_df, equity=equity_df, metrics=metrics, report_md=report_md)


def write_outputs(result: BacktestResult, out_dir: str | Path) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    result.trades.to_csv(out / "trades.csv", index=False)
    result.equity.to_csv(out / "equity.csv", index=False)
    (out / "metrics.json").write_text(json.dumps(result.metrics, indent=2, default=str), encoding="utf-8")
    (out / "report.md").write_text(result.report_md, encoding="utf-8")
