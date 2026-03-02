import pytest
import pandas as pd
import numpy as np
import bt
from framework.strategies.momentum import MomentumStrategy

def test_momentum_strategy_correctness():
    """
    Test that the MomentumStrategy correctly identifies the winning asset.
    """
    # Create mock data: 
    # Stock A goes up consistently.
    # Stock B goes down consistently.
    dates = pd.date_range("2020-01-01", periods=300, freq="B")
    
    # Stock A: Starts at 100, goes up 0.1% per day
    price_a = 100 * (1 + 0.001) ** np.arange(300)
    # Stock B: Starts at 100, goes down 0.1% per day
    price_b = 100 * (1 - 0.001) ** np.arange(300)
    
    df = pd.DataFrame({
        "A": price_a,
        "B": price_b
    }, index=dates)
    
    # Instantiate strategy
    # lookback 1 month (approx 21 days), hold 1 month
    strategy = MomentumStrategy(lookback_period=1, lag_period=0, n_long=1, use_absolute_momentum=False)
    bt_strategy = strategy.build_strategy(df)
    
    # Run backtest
    backtest = bt.Backtest(bt_strategy, df)
    res = bt.run(backtest)
    
    # Verify that we only held Stock A eventually
    # The weights at the end should be 1.0 for A and 0.0 for B
    weights = res.get_security_weights()
    last_weights = weights.iloc[-1]
    
    assert last_weights["A"] > 0.99
    assert last_weights["B"] < 0.01
    
    # Verify the CAGR is positive (since we hold the winning stock)
    assert res.stats.loc["cagr", "MomentumStrategy"] > 0
