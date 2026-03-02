"""
Analytics Module - Comparison engine for backtest results.

Provides tools to align and compare multiple backtest runs using QuantStats.
"""

import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any

import pandas as pd
import numpy as np
import quantstats as qs


class ComparisonEngine:
    """
    Standalone engine to process and align multiple backtest results.

    Features:
    - Load run data from SQLite (metadata) and Parquet (equity curves)
    - Align time-series across different strategies/benchmarks
    - Compute comparative risk metrics using QuantStats
    """

    def __init__(self, 
                 db_path: Optional[str] = None,
                 results_dir: Optional[str] = None):
        """
        Initialize the ComparisonEngine.

        Args:
            db_path: Path to SQLite database with backtest metadata.
                    If None, uses default config path.
            results_dir: Directory containing Parquet equity curve files.
                        If None, uses default config path.
        """
        from ..config import get_config
        from .registry import ResultRegistry

        config = get_config()
        
        if db_path is None:
            db_path = getattr(config, 'db_path', 'results/results.db')
        self.db_path = db_path
        
        if results_dir is None:
            results_dir = str(getattr(config, 'results_dir', Path(__file__).parent.parent.parent / "results"))
        self.results_dir = Path(results_dir)
        
        # Initialize registry for metadata access
        self.registry = ResultRegistry(db_path=db_path)

    def load_run_data(self, run_id: str) -> Dict[str, Any]:
        """
        Load metadata from SQLite and equity curves from Parquet.

        Args:
            run_id: Unique identifier for the backtest run.

        Returns:
            Dictionary containing:
                - metadata: Run metadata (from SQLite)
                - equity_curve: Time-series equity data (from Parquet)
                - returns: Daily returns series
        """
        # Load metadata from registry
        metadata = self.registry.get_run(run_id)
        if metadata is None:
            raise ValueError(f"Run ID '{run_id}' not found in database")

        # Load equity curve from Parquet
        equity_path = self.results_dir / f"{run_id}_equity.parquet"
        
        if not equity_path.exists():
            # Return empty data if equity file doesn't exist (e.g., old runs)
            return {
                "metadata": metadata,
                "equity_curve": pd.DataFrame(),
                "returns": pd.Series(dtype=float),
                "prices": pd.Series(dtype=float)
            }

        equity_curve = pd.read_parquet(equity_path)
        
        # Calculate returns series
        if not equity_curve.empty:
            # Get the first column as the strategy returns
            first_col = equity_curve.columns[0]
            prices = equity_curve[first_col].dropna()
            
            # Calculate daily returns
            returns = prices.pct_change().dropna()
            
            # Ensure index is timezone-naive for consistency
            if hasattr(returns.index, 'tz') and returns.index.tz is not None:
                returns.index = returns.index.tz_localize(None)
        else:
            prices = pd.Series(dtype=float)
            returns = pd.Series(dtype=float)

        return {
            "metadata": metadata,
            "equity_curve": equity_curve,
            "returns": returns,
            "prices": prices
        }

    def align_series(self, 
                     strategy_id: str, 
                     benchmark_id: str,
                     join_type: str = 'inner') -> Tuple[pd.Series, pd.Series]:
        """
        Align two equity curves on their Date index.

        Args:
            strategy_id: Run ID of the primary strategy.
            benchmark_id: Run ID or ticker for the benchmark (e.g., "SPY").
            join_type: How to handle date mismatches:
                      - 'inner': Keep only overlapping dates (default)
                      - 'outer': Keep all dates, fill missing with NaN
                      - 'left': Keep strategy dates, fill benchmark as needed

        Returns:
            Tuple of (aligned_strategy_returns, aligned_benchmark_returns)
            Both series are re-based to $100 at the start of the common period.
        """
        # Load strategy data
        strategy_data = self.load_run_data(strategy_id)
        strategy_prices = strategy_data["prices"]
        
        # Load benchmark data
        if self._is_market_index(benchmark_id):
            # Fetch market index data
            benchmark_prices = self._fetch_market_index(benchmark_id, 
                                                        strategy_prices.index[0],
                                                        strategy_prices.index[-1])
        else:
            benchmark_data = self.load_run_data(benchmark_id)
            benchmark_prices = benchmark_data["prices"]

        # Align the two series on date index
        if join_type == 'inner':
            common_index = strategy_prices.index.intersection(benchmark_prices.index)
        elif join_type == 'outer':
            common_index = strategy_prices.index.union(benchmark_prices.index)
        elif join_type == 'left':
            common_index = strategy_prices.index
        else:
            raise ValueError(f"Unknown join_type: {join_type}")

        # Re-base both to $100 at start of common period
        if len(common_index) == 0:
            return pd.Series(dtype=float), pd.Series(dtype=float)

        # Get price data for the common index
        strategy_aligned = strategy_prices.reindex(common_index)
        benchmark_aligned = benchmark_prices.reindex(common_index)

        # Forward fill any gaps
        strategy_aligned = strategy_aligned.ffill()
        benchmark_aligned = benchmark_aligned.ffill()

        # Re-base both series to $100 at start of common period
        strat_start_price = strategy_aligned.iloc[0]
        bench_start_price = benchmark_aligned.iloc[0]
        
        strategy_rebased = (strategy_aligned / strat_start_price) * 100
        benchmark_rebased = (benchmark_aligned / bench_start_price) * 100

        # Calculate returns series from rebased prices
        strategy_returns = strategy_rebased.pct_change().dropna()
        benchmark_returns = benchmark_rebased.pct_change().dropna()

        return strategy_returns, benchmark_returns

    def _is_market_index(self, identifier: str) -> bool:
        """Check if an identifier is a market index ticker."""
        # Common market indices
        market_indices = {'SPY', 'QQQ', 'DIA', 'IWM', 'AGG', 'TLT', 'VTI', 'VOO'}
        return identifier.upper() in market_indices

    def _fetch_market_index(self, 
                            ticker: str, 
                            start_date: pd.Timestamp,
                            end_date: pd.Timestamp) -> pd.Series:
        """
        Fetch market index data from cache or Yahoo Finance.

        Args:
            ticker: Market index ticker (e.g., 'SPY', 'QQQ')
            start_date: Start date for the data
            end_date: End date for the data

        Returns:
            Series of adjusted close prices
        """
        from .data_manager import DataManager

        dm = DataManager()
        
        # Fetch single ticker data
        df = dm.fetch_ticker_data(ticker.upper(), start_date, end_date)
        
        if df.empty or 'Adj Close' not in df.columns:
            raise ValueError(f"Could not fetch data for market index: {ticker}")

        return df['Adj Close'].dropna()

    def compute_comparative_metrics(self, 
                                    strategy_returns: pd.Series,
                                    benchmark_returns: pd.Series) -> Dict[str, Any]:
        """
        Compute comparative risk metrics using QuantStats.

        Args:
            strategy_returns: Daily returns series for the strategy.
            benchmark_returns: Daily returns series for the benchmark.

        Returns:
            Dictionary containing:
                - strategy_metrics: Full QuantStats metrics for strategy
                - benchmark_metrics: Full QuantStats metrics for benchmark
                - comparison_table: Side-by-side comparison
                - excess_returns: Strategy minus benchmark returns
        """
        # Ensure no NaN values
        strategy_returns = strategy_returns.dropna()
        benchmark_returns = benchmark_returns.dropna()

        # Get common dates for fair comparison
        common_index = strategy_returns.index.intersection(benchmark_returns.index)
        if len(common_index) < 10:
            return {
                "error": "Insufficient overlapping data points (need at least 10)"
            }

        strat_subset = strategy_returns.loc[common_index]
        bench_subset = benchmark_returns.loc[common_index]

        # Calculate excess returns
        excess_returns = strat_subset - bench_subset

        # Build comparison dictionary
        result = {
            "strategy_metrics": self._calculate_full_metrics(strat_subset, "Strategy"),
            "benchmark_metrics": self._calculate_full_metrics(bench_subset, "Benchmark"),
            "excess_returns": excess_returns,
            "comparison_summary": self._build_comparison_summary(strat_subset, bench_subset)
        }

        return result

    def _calculate_full_metrics(self, returns: pd.Series, name: str) -> Dict[str, float]:
        """
        Calculate comprehensive metrics for a returns series.

        Args:
            returns: Daily returns series
            name: Label for this series

        Returns:
            Dictionary of metrics
        """
        if len(returns) < 2:
            return {
                "name": name,
                "sharpe": 0.0,
                "sortino": 0.0,
                "calmar": 0.0,
                "prob_sharpe": 0.0,
                "max_drawdown": 0.0,
                "value_at_risk": 0.0,
                "expected_shortfall": 0.0,
                "cagr": 0.0,
                "total_return": 0.0,
                "volatility": 0.0
            }

        metrics = {
            "name": name,
            # Risk-adjusted returns
            "sharpe": float(qs.stats.sharpe(returns)),
            "sortino": float(qs.stats.sortino(returns)),
            "calmar": float(qs.stats.calmar(returns)),
            # Probabilistic Sharpe Ratio
            "prob_sharpe": float(qs.stats.probabilistic_sharpe_ratio(returns)),
            # Drawdown metrics
            "max_drawdown": float(qs.stats.max_drawdown(returns)),
            # Tail risk
            "value_at_risk": float(qs.stats.value_at_risk(returns)),
            "expected_shortfall": float(qs.stats.expected_shortfall(returns)),
            # Performance
            "cagr": float(qs.stats.cagr(returns)),
            "total_return": float(qs.stats.comp(returns)),  # cumulative returns
            "volatility": float(qs.stats.volatility(returns))
        }

        return metrics

    def _build_comparison_summary(self, 
                                  strategy: pd.Series,
                                  benchmark: pd.Series) -> Dict[str, float]:
        """
        Build a summary comparison table.

        Args:
            strategy: Strategy returns series
            benchmark: Benchmark returns series

        Returns:
            Dictionary with comparative metrics
        """
        # Calculate excess returns
        excess = strategy - benchmark
        
        # Alpha (excess return over benchmark)
        alpha = excess.mean() * 252  # Annualized
        
        # Beta (sensitivity to market)
        cov = strategy.cov(benchmark)
        var = benchmark.var()
        beta = cov / var if var != 0 else 1.0
        
        # Information ratio
        tracking_error = excess.std() * np.sqrt(252)
        information_ratio = alpha / tracking_error if tracking_error != 0 else 0.0

        return {
            "alpha": float(alpha),
            "beta": float(beta),
            "information_ratio": float(information_ratio),
            "correlation": float(strategy.corr(benchmark))
        }

    def generate_comparison_report(self,
                                   strategy_id: str,
                                   benchmark_id: str,
                                   output_dir: Optional[str] = None) -> str:
        """
        Generate a complete comparison report as HTML.

        Args:
            strategy_id: Primary strategy run ID
            benchmark_id: Benchmark run ID or market ticker
            output_dir: Directory to save the HTML file

        Returns:
            Path to generated HTML file
        """
        # Align and compute metrics
        returns = self.align_series(strategy_id, benchmark_id)
        
        if len(returns[0]) < 10:
            raise ValueError("Insufficient data for comparison")

        metrics = self.compute_comparative_metrics(returns[0], returns[1])

        # Generate HTML report using QuantStats
        strategy_returns = returns[0]
        benchmark_returns = returns[1]

        # Create comparison tearsheet
        output_path = self._save_comparison_html(
            strategy_returns, 
            benchmark_returns,
            metrics,
            strategy_id,
            benchmark_id,
            output_dir
        )

        return output_path

    def _save_comparison_html(self,
                              strategy_ret: pd.Series,
                              benchmark_ret: pd.Series,
                              metrics: Dict[str, Any],
                              strategy_name: str,
                              benchmark_name: str,
                              output_dir: Optional[str]) -> str:
        """
        Save comparison report as HTML.

        Args:
            strategy_ret: Strategy returns
            benchmark_ret: Benchmark returns
            metrics: Computed metrics dictionary
            strategy_name: Name for strategy
            benchmark_name: Name for benchmark
            output_dir: Output directory

        Returns:
            Path to generated file
        """
        if output_dir is None:
            output_dir = self.results_dir / "comparisons"
        else:
            output_dir = Path(output_dir)
        
        output_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"comparison_{strategy_name}_vs_{benchmark_name}_{timestamp}.html"
        filepath = output_dir / filename

        # Generate HTML using QuantStats' built-in reporting
        # Use qs.reports.html to generate full tearsheet with charts
        # Add a small random noise to strategy returns if all identical (handles zero-return case)
        strategy_ret_clean = strategy_ret.copy()
        if len(strategy_ret_clean.unique()) <= 1:
            # Strategy has all same returns (likely all zeros), add tiny noise
            np.random.seed(42)
            strategy_ret_clean = strategy_ret_clean + np.random.normal(0, 1e-6, len(strategy_ret_clean))
        
        qs.reports.html(
            returns=strategy_ret_clean,
            benchmark=benchmark_ret,
            output=str(filepath),
            title=f"Comparison: {strategy_name} vs {benchmark_name}",
            compounded=True,
            periods_per_year=252
        )

        return str(filepath)
