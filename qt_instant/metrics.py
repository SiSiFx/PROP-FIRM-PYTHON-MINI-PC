from __future__ import annotations

from dataclasses import asdict
from typing import Any

import pandas as pd

from .config import QTInstantRules


def _day(ts: pd.Timestamp) -> pd.Timestamp:
    return ts.normalize()


def _equity_at_or_before(equity: pd.DataFrame, t: pd.Timestamp) -> float:
    if equity.empty:
        return float("nan")
    eq = equity.sort_values("time")
    if eq["time"].dtype == object:
        eq = eq.copy()
        eq["time"] = pd.to_datetime(eq["time"], utc=True)
    eq = eq[eq["time"] <= t]
    if eq.empty:
        return float("nan")
    return float(eq.iloc[-1]["equity"])


def _daily_pnl_series(
    *,
    ohlc_index: pd.DatetimeIndex,
    trades: pd.DataFrame,
    initial_balance: float,
) -> pd.DataFrame:
    if len(ohlc_index) == 0:
        return pd.DataFrame(columns=["day", "pnl", "pnl_pct"])

    start_day = _day(pd.Timestamp(ohlc_index.min()))
    end_day = _day(pd.Timestamp(ohlc_index.max()))
    days = pd.date_range(start_day, end_day, freq="D", tz=ohlc_index.tz)
    daily = pd.DataFrame({"day": days})
    daily["pnl"] = 0.0

    if trades is not None and not trades.empty:
        tmp = trades.copy()
        tmp["day"] = pd.to_datetime(tmp["exit_time"], utc=True).dt.normalize()
        g = tmp.groupby("day", dropna=False)["pnl"].sum()
        daily = daily.set_index("day")
        daily.loc[g.index, "pnl"] = g.values
        daily = daily.reset_index()

    daily["pnl_pct"] = daily["pnl"] / float(initial_balance)
    return daily


def _max_daily_drawdown_pct(equity: pd.DataFrame) -> float:
    if equity.empty:
        return 0.0
    eq = equity.sort_values("time").copy()
    eq["time"] = pd.to_datetime(eq["time"], utc=True)
    eq["day"] = eq["time"].dt.normalize()

    max_dd = 0.0
    for _, g in eq.groupby("day"):
        g = g.sort_values("time")
        day_start = float(g.iloc[0]["equity"])
        day_min = float(g["equity"].min())
        if day_start > 0:
            dd = (day_start - day_min) / day_start
            max_dd = max(max_dd, dd)
    return float(max_dd)


def _check_daily_loss(
    *,
    equity: pd.DataFrame,
    daily_loss_max_pct: float,
) -> dict[str, Any]:
    if equity.empty:
        return {"breached": False, "breach_time": None}

    eq = equity.sort_values("time").copy()
    eq["time"] = pd.to_datetime(eq["time"], utc=True)
    eq["day"] = eq["time"].dt.normalize()

    breached = False
    breach_time = None

    current_day = None
    day_start_equity = None
    for _, row in eq.iterrows():
        d = row["day"]
        if current_day is None or d != current_day:
            current_day = d
            day_start_equity = float(row["equity"])
        floor = day_start_equity * (1 - daily_loss_max_pct)
        if float(row["equity"]) <= floor:
            breached = True
            breach_time = row["time"]
            break

    return {"breached": breached, "breach_time": breach_time}


def _check_total_loss(
    *,
    equity: pd.DataFrame,
    initial_balance: float,
    total_loss_max_pct: float,
) -> dict[str, Any]:
    if equity.empty:
        return {"breached": False, "breach_time": None}
    floor = float(initial_balance) * (1 - total_loss_max_pct)
    eq = equity.sort_values("time").copy()
    eq["time"] = pd.to_datetime(eq["time"], utc=True)
    hit = eq[eq["equity"] <= floor]
    if hit.empty:
        return {"breached": False, "breach_time": None}
    return {"breached": True, "breach_time": pd.to_datetime(hit.iloc[0]["time"], utc=True)}


def _check_max_risk_breach(*, equity: pd.DataFrame) -> dict[str, Any]:
    if equity.empty or "event" not in equity.columns:
        return {"breached": False, "breach_time": None}
    eq = equity.sort_values("time").copy()
    eq["time"] = pd.to_datetime(eq["time"], utc=True)
    hit = eq[eq["event"] == "breach:max_risk"]
    if hit.empty:
        return {"breached": False, "breach_time": None}
    return {"breached": True, "breach_time": pd.to_datetime(hit.iloc[0]["time"], utc=True)}


def _consistency_ok(
    *,
    daily: pd.DataFrame,
    total_profit: float,
    max_share: float,
) -> dict[str, Any]:
    if total_profit <= 0:
        return {"ok": True, "max_day_profit": 0.0, "limit": 0.0}
    pos = daily.copy()
    pos = pos[pos["pnl"] > 0]
    if pos.empty:
        return {"ok": True, "max_day_profit": 0.0, "limit": max_share * total_profit}
    max_day_profit = float(pos["pnl"].max())
    limit = float(max_share * total_profit)
    return {"ok": max_day_profit <= limit, "max_day_profit": max_day_profit, "limit": limit}


def compute_qt_instant_metrics(
    *,
    ohlc_index: pd.DatetimeIndex,
    initial_balance: float,
    rules: QTInstantRules,
    trades: pd.DataFrame,
    equity: pd.DataFrame,
    target_hit_time: pd.Timestamp | None,
    symbol: str,
    timeframe: str,
    strategy: str,
) -> tuple[dict[str, Any], str]:
    target_balance = float(initial_balance) * (1 + rules.profit_target_pct)

    if equity.empty:
        end_balance = float(initial_balance)
    else:
        end_balance = float(equity.sort_values("time").iloc[-1]["equity"])

    min_equity = float(initial_balance) if equity.empty else float(pd.to_numeric(equity["equity"]).min())
    max_total_drawdown_pct = (float(initial_balance) - float(min_equity)) / float(initial_balance)
    max_daily_drawdown_pct = _max_daily_drawdown_pct(equity)

    target_time = pd.to_datetime(target_hit_time, utc=True) if target_hit_time is not None else None
    check_time = target_time if target_time is not None else pd.to_datetime(ohlc_index.max(), utc=True)
    balance_at_check = _equity_at_or_before(equity, check_time)

    daily_all = _daily_pnl_series(ohlc_index=ohlc_index, trades=trades, initial_balance=initial_balance)
    daily_check = daily_all[daily_all["day"] <= check_time.normalize()] if not daily_all.empty else daily_all

    daily_loss = _check_daily_loss(equity=equity, daily_loss_max_pct=rules.daily_loss_max_pct)
    total_loss = _check_total_loss(
        equity=equity,
        initial_balance=initial_balance,
        total_loss_max_pct=rules.total_loss_max_pct,
    )
    max_risk = _check_max_risk_breach(equity=equity)

    trading_days = 0
    if trades is not None and not trades.empty:
        td = pd.to_datetime(trades["entry_time"], utc=True).dt.normalize().nunique()
        trading_days = int(td)

    profit_pct_at_check = (balance_at_check / initial_balance) - 1
    total_profit_at_check = balance_at_check - initial_balance

    consistency = _consistency_ok(
        daily=daily_check,
        total_profit=total_profit_at_check,
        max_share=rules.consistency_max_share,
    )

    hit_target = bool(balance_at_check >= target_balance)
    min_days_ok = bool(trading_days >= rules.min_trading_days)
    dd_ok = (not daily_loss["breached"]) and (not total_loss["breached"])
    max_risk_ok = not bool(max_risk["breached"])
    payout_eligible = bool(hit_target and min_days_ok and dd_ok and max_risk_ok and consistency["ok"])

    days_to_hit_5pct = None
    if target_time is not None:
        start_day = pd.to_datetime(ohlc_index.min(), utc=True).normalize()
        days_to_hit_5pct = int((target_time.normalize() - start_day).days + 1)

    metrics: dict[str, Any] = {
        "meta": {
            "symbol": symbol,
            "timeframe": timeframe,
            "strategy": strategy,
        },
        "rules": asdict(rules),
        "initial_balance": float(initial_balance),
        "end_balance": float(end_balance),
        "target_balance": float(target_balance),
        "target_hit_time": str(target_time) if target_time is not None else None,
        "check_time": str(check_time),
        "balance_at_check": float(balance_at_check),
        "profit_pct_at_check": float(profit_pct_at_check),
        "days_to_hit_5pct": days_to_hit_5pct,
        "min_equity": float(min_equity),
        "max_daily_drawdown_pct": float(max_daily_drawdown_pct),
        "max_total_drawdown_pct": float(max_total_drawdown_pct),
        "trading_days": trading_days,
        "daily_loss": {
            "breached": bool(daily_loss["breached"]),
            "breach_time": str(daily_loss["breach_time"]) if daily_loss["breach_time"] is not None else None,
        },
        "total_loss": {
            "breached": bool(total_loss["breached"]),
            "breach_time": str(total_loss["breach_time"]) if total_loss["breach_time"] is not None else None,
        },
        "max_risk": {
            "breached": bool(max_risk["breached"]),
            "breach_time": str(max_risk["breach_time"]) if max_risk["breach_time"] is not None else None,
            "limit_pct": float(rules.max_risk_per_trade_pct) if rules.max_risk_per_trade_pct is not None else 0.0,
        },
        "consistency": consistency,
        "consistency_pass": bool(consistency["ok"]),
        "payout_eligible_at_check": payout_eligible,
        "payout_eligible": payout_eligible,
    }

    report_md = "\n".join(
        [
            f"# QT Instant report — {strategy} — {symbol} {timeframe}",
            "",
            "## Summary", 
            f"- Initial balance: {initial_balance:,.2f}",
            f"- Balance at check: {balance_at_check:,.2f} ({profit_pct_at_check*100:.2f}%)",
            f"- Target: {target_balance:,.2f} (+{rules.profit_target_pct*100:.1f}%)",
            f"- Target hit time: {target_time if target_time is not None else 'N/A'}",
            f"- Trading days: {trading_days} (min {rules.min_trading_days})",
            "",
            "## Constraints", 
            f"- Daily loss breached: {daily_loss['breached']} ({daily_loss['breach_time'] if daily_loss['breach_time'] is not None else 'N/A'})",
            f"- Total loss breached: {total_loss['breached']} ({total_loss['breach_time'] if total_loss['breach_time'] is not None else 'N/A'})",
            f"- Max risk breached: {max_risk['breached']} ({max_risk['breach_time'] if max_risk['breach_time'] is not None else 'N/A'})",
            f"- Consistency ok: {consistency['ok']} (max day profit={consistency['max_day_profit']}, limit={consistency['limit']})",
            "",
            f"## Payout eligibility at check: {payout_eligible}",
            "",
        ]
    )

    return metrics, report_md
