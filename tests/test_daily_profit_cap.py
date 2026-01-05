import pandas as pd

from qt_instant.config import EngineConfig, SymbolCosts
from qt_instant.engine import run_backtest


class _Strat:
    name = "shot"

    class params:
        rr_target = 2.0

    max_trades_per_day = 10
    risk_per_trade_pct = 0.01


class _Features:
    def __init__(self, idx):
        # two signals same day; cap should allow only the first after it hits TP
        self.signal_long = pd.Series([True, True, False, False, False], index=idx)
        self.signal_short = pd.Series([False, False, False, False, False], index=idx)
        self.stop_dist = pd.Series([1.0] * len(idx), index=idx)


def test_daily_profit_cap_blocks_new_entries_same_day():
    idx = pd.to_datetime(
        [
            "2025-01-01 00:00:00Z",
            "2025-01-01 00:05:00Z",
            "2025-01-01 00:10:00Z",
            "2025-01-01 00:15:00Z",
            "2025-01-01 00:20:00Z",
        ]
    )
    # Bar1 triggers entry (at open of bar2=100)
    # Bar2 hits TP, profit exceeds cap (cap=0.001 => +0.1% of day start = $10)
    df = pd.DataFrame(
        {
            "open": [100, 100, 100, 100, 100],
            "high": [100, 100, 103, 100, 100],
            "low": [100, 100, 99, 100, 100],
            "close": [101, 101, 101, 101, 101],
            "volume": [0, 0, 0, 0, 0],
        },
        index=idx,
    )

    res = run_backtest(
        df,
        symbol="X",
        timeframe="M5",
        strategy=_Strat(),
        features=_Features(idx),
        engine_cfg=EngineConfig(initial_balance=10_000.0, daily_profit_cap_pct=0.001),
        costs=SymbolCosts(),
    )

    assert len(res.trades) == 1
