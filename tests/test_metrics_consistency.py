import pandas as pd

from qt_instant.config import QTInstantRules
from qt_instant.metrics import compute_qt_instant_metrics


def test_consistency_violated():
    idx = pd.to_datetime(["2025-01-01 00:00:00Z", "2025-01-02 00:00:00Z"])
    trades = pd.DataFrame(
        [
            {
                "entry_time": "2025-01-01 00:00:00Z",
                "exit_time": "2025-01-01 01:00:00Z",
                "pnl": 300.0,
            },
            {
                "entry_time": "2025-01-02 00:00:00Z",
                "exit_time": "2025-01-02 01:00:00Z",
                "pnl": 100.0,
            },
        ]
    )
    equity = pd.DataFrame(
        [
            {"time": "2025-01-01 00:00:00Z", "equity": 10_000.0, "event": "start"},
            {"time": "2025-01-01 01:00:00Z", "equity": 10_300.0, "event": "exit"},
            {"time": "2025-01-02 01:00:00Z", "equity": 10_400.0, "event": "exit"},
        ]
    )
    rules = QTInstantRules(profit_target_pct=0.01, consistency_max_share=0.25)

    metrics, _ = compute_qt_instant_metrics(
        ohlc_index=idx,
        initial_balance=10_000.0,
        rules=rules,
        trades=trades,
        equity=equity,
        target_hit_time=pd.Timestamp("2025-01-02 01:00:00Z"),
        symbol="X",
        timeframe="M5",
        strategy="shot",
    )
    assert metrics["consistency"]["ok"] is False
