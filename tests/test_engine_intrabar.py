import pandas as pd

from qt_instant.config import EngineConfig, SymbolCosts
from qt_instant.engine import Side, run_backtest


class _Strat:
    name = "shot"

    class params:
        rr_target = 2.0

    max_trades_per_day = 1
    risk_per_trade_pct = 0.01


class _Features:
    def __init__(self, idx):
        self.signal_long = pd.Series([False, True, False, False], index=idx)
        self.signal_short = pd.Series([False, False, False, False], index=idx)
        self.stop_dist = pd.Series([1.0, 1.0, 1.0, 1.0], index=idx)


def test_sl_tp_same_bar_prefers_sl():
    idx = pd.to_datetime(
        [
            "2025-01-01 00:00:00Z",
            "2025-01-01 00:05:00Z",
            "2025-01-01 00:10:00Z",
            "2025-01-01 00:15:00Z",
        ]
    )
    df = pd.DataFrame(
        {
            "open": [100, 100, 100, 100],
            "high": [100, 100, 103, 100],
            "low": [100, 100, 97, 100],
            "close": [100, 101, 100, 100],
            "volume": [0, 0, 0, 0],
        },
        index=idx,
    )

    res = run_backtest(
        df,
        symbol="X",
        timeframe="M5",
        strategy=_Strat(),
        features=_Features(idx),
        engine_cfg=EngineConfig(initial_balance=10_000.0),
        costs=SymbolCosts(),
    )

    assert len(res.trades) == 1
    assert res.trades.iloc[0]["exit_reason"] == "sl_tp_same_bar"
