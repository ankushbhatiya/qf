"""
Momentum Strategy Module - Relative and Absolute momentum strategies.
"""

from typing import Dict, Any

import bt
import pandas as pd


class MomentumStrategy:
    """
    Momentum-based trading strategy.
    
    Strategy Logic:
    1. Relative Momentum: Rank assets by momentum score.
    2. Absolute Momentum (Optional): Only invest if the asset's return is positive.
    3. Trend Filter (Optional): Only invest if the benchmark is above its MA.
    """
    
    def __init__(self,
                 lookback_period: int = 12,
                 lag_period: int = 1,
                 n_long: int = 50,
                 use_absolute_momentum: bool = True,
                 use_trend_filter: bool = False):
        self.lookback_period = lookback_period
        self.lag_period = lag_period
        self.n_long = n_long
        self.use_absolute_momentum = use_absolute_momentum
        self.use_trend_filter = use_trend_filter
        
        self._name = "MomentumStrategy"
    
    def get_name(self) -> str:
        return self._name
    
    def get_parameters(self) -> Dict[str, Any]:
        return {
            "lookback_period": self.lookback_period,
            "lag_period": self.lag_period,
            "n_long": self.n_long,
            "use_absolute_momentum": self.use_absolute_momentum,
            "use_trend_filter": self.use_trend_filter
        }
    
    def build_strategy(self, data: pd.DataFrame) -> bt.Strategy:
        lookback_days = self.lookback_period * 21
        lag_days = self.lag_period * 21
        
        # Define Algos
        algos = [
            bt.algos.RunMonthly(),
            bt.algos.SelectAll(),
        ]
        
        # Absolute Momentum: Only assets with positive return over lookback
        if self.use_absolute_momentum:
            # Calculate returns manually for SelectWhere
            returns = data.pct_change(lookback_days).shift(lag_days)
            algos.append(bt.algos.SelectWhere(returns > 0))
            
        # Relative Momentum: Rank and select top N
        algos.append(
            bt.algos.SelectMomentum(
                n=self.n_long,
                lookback=pd.DateOffset(days=lookback_days),
                lag=pd.DateOffset(days=lag_days)
            )
        )
        
        algos.extend([
            bt.algos.WeighEqually(),
            bt.algos.Rebalance()
        ])
        
        return bt.Strategy(self._name, algos)
    
    def validate_parameters(self, params: Dict[str, Any]) -> bool:
        required_params = ["lookback_period", "holding_period", "n_long"]
        
        for param in required_params:
            if param not in params:
                raise ValueError(f"Missing required parameter: {param}")
        
        if params["lookback_period"] < 1:
            raise ValueError("lookback_period must be >= 1")
        
        if params["holding_period"] < 1:
            raise ValueError("holding_period must be >= 1")
        
        if params["n_long"] < 1:
            raise ValueError("n_long must be >= 1")
        
        if "n_short" in params and params["n_short"] < 0:
            raise ValueError("n_short must be >= 0")
        
        return True


class SimpleMovingAverageStrategy:
    def __init__(self, fast_ma: int = 50, slow_ma: int = 200):
        self.fast_ma = fast_ma
        self.slow_ma = slow_ma
        self._name = "SMA_Crossover"
    
    def get_name(self) -> str:
        return self._name
    
    def get_parameters(self) -> Dict[str, Any]:
        return {
            "fast_ma": self.fast_ma,
            "slow_ma": self.slow_ma
        }
    
    def build_strategy(self, data: pd.DataFrame) -> bt.Strategy:
        return bt.Strategy(
            self._name,
            [
                bt.algos.RunMonthly(),
                bt.algos.SelectAll(),
                bt.algos.WeighEqually(),
                bt.algos.Rebalance()
            ]
        )
    
    def validate_parameters(self, params: Dict[str, Any]) -> bool:
        if params["fast_ma"] < 1 or params["slow_ma"] < 1:
            raise ValueError("MA periods must be >= 1")
        if params["fast_ma"] >= params["slow_ma"]:
            raise ValueError("fast_ma must be < slow_ma")
        return True
