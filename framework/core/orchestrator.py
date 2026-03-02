"""
Orchestrator Module - Main backtest execution engine.
"""

import os
import math
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List

import pandas as pd
import bt

# Import config for paths
from ..config import get_config


class Orchestrator:
    """
    The "Glue" that executes backtest simulations.
    
    Coordinates all components:
    - Receives Universe, Strategy, and DateRange
    - Fetches/Aligns data via DataManager
    - Runs the bt.Backtest with standardized costs
    - Serializes results to ResultRegistry
    """
    
    def __init__(self,
                 data_dir: Optional[str] = None,
                 results_dir: Optional[str] = None):
        config_obj = get_config()
        
        if data_dir is None:
            data_dir = str(config_obj.data_dir)
        self.data_dir = data_dir
        
        if results_dir is None:
            results_dir = str(config_obj.results_dir)
        self.results_dir = results_dir
        os.makedirs(self.results_dir, exist_ok=True)
        
        # Initialize components
        from .data_manager import DataManager
        from .registry import ResultRegistry
        
        self.data_manager = DataManager(cache_dir=data_dir)
        db_path = config_obj.db_path
        self.registry = ResultRegistry(db_path=db_path)
    
    def _generate_run_id(self, strategy_name: str, params: Dict[str, Any]) -> str:
        """
        Generate a descriptive run ID including strategy and configuration info.
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        param_parts = []
        for key in ['lookback_period', 'holding_period', 'n_long', 'n_short']:
            if key in params:
                val = params[key]
                friendly_key = key.replace('_', '-')
                param_parts.append(f"{friendly_key}-{val}")
        
        param_str = "_".join(param_parts) if param_parts else "default"
        return f"{strategy_name}_{param_str}_{timestamp}"
    
    def _compute_metrics(self, result) -> Dict[str, float]:
        """Compute standard risk metrics from backtest results."""
        metrics = {}
        
        try:
            stats = result.stats
            
            if not stats.empty:
                s = stats.iloc[:, 0]
                
                metrics["cagr"] = float(s.get('cagr', 0))
                metrics["sharpe"] = float(s.get('daily_sharpe', 0))
                metrics["max_drawdown"] = abs(float(s.get('max_drawdown', 0)))
                
                metrics["total_returns"] = float(s.get('total_return', 0))
                metrics["volatility"] = float(s.get('daily_vol', 0)) * (252 ** 0.5)
                
                for k, v in metrics.items():
                    if pd.isna(v):
                        metrics[k] = 0.0
        except Exception as e:
            print(f"Error computing metrics: {e}")
            metrics = {"cagr": 0, "sharpe": 0, "max_drawdown": 0}
            
        return metrics
    
    def run_backtest(self,
                     universe_name: str,
                     strategy_name: str,
                     start_date: str,
                     end_date: str,
                     universe_params: Optional[Dict[str, Any]] = None,
                     strategy_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        run_id = self._generate_run_id(strategy_name, strategy_params or {})
        
        start_dt = pd.Timestamp(start_date)
        end_dt = pd.Timestamp(end_date)
        
        from ..universes import SP500Historical, StaticUniverse
        
        if universe_name == "SP500Historical":
            universe = SP500Historical()
        elif universe_name == "StaticUniverse":
            tickers = universe_params.get("tickers", ["SPY", "QQQ"]) if universe_params else ["SPY"]
            universe = StaticUniverse(tickers)
        else:
            raise ValueError(f"Unknown universe: {universe_name}")
        
        all_tickers = universe.get_all_tickers()
        
        print(f"Fetching data for {len(all_tickers)} tickers...")
        price_data = self.data_manager.get_price_data(
            all_tickers, start_dt, end_dt
        )
        
        if price_data.empty:
            raise ValueError("No price data available for the selected period")
        
        print("Applying universe mask...")
        masked_data = self._apply_universe_mask(price_data, universe, start_dt, end_dt)
        
        if masked_data.empty:
            raise ValueError(
                "No valid data after applying universe mask. "
                "Check date range and universe membership."
            )
        
        from .strategy_factory import StrategyFactory
        
        factory = StrategyFactory()
        strategy = factory.create_strategy(strategy_name, **(strategy_params or {}))
        
        bt_strategy = strategy.build_strategy(masked_data)
        
        bt_backtest = bt.Backtest(
            bt_strategy,
            masked_data,
            name=run_id,
            commissions=lambda q, p: abs(q) * p * 0.001
        )
        
        print("Running backtest...")
        result = bt.run(bt_backtest)
        
        if result is None:
            raise ValueError("Backtest failed - no results returned")
        
        metrics = self._compute_metrics(result)
        
        param_str = ", ".join(f"{k}={v}" for k, v in (strategy_params or {}).items())
        description = f"{strategy_name}: {param_str}" if param_str else strategy_name
        
        self.registry.save_run(
            run_id=run_id,
            strategy_name=strategy_name,
            universe_name=universe_name,
            start_date=start_date,
            end_date=end_date,
            parameters=strategy_params or {},
            metrics=metrics,
            description=description
        )
        
        self._save_time_series_data(run_id, result)
        
        return {
            "run_id": run_id,
            "strategy_name": strategy_name,
            "universe_name": universe_name,
            "start_date": start_date,
            "end_date": end_date,
            "metrics": metrics,
            "result": result
        }
    
    def _apply_universe_mask(self, 
                             price_data: pd.DataFrame,
                             universe,
                             start_dt: pd.Timestamp,
                             end_dt: pd.Timestamp) -> pd.DataFrame:
        """Apply universe mask to price data for survivorship-bias-free backtest."""
        all_universe_tickers = universe.get_all_tickers()
        
        available_tickers = [t for t in all_universe_tickers if t in price_data.columns]
        
        if not available_tickers:
            return pd.DataFrame()
        
        mask = pd.DataFrame(False, index=price_data.index, columns=available_tickers)
        
        for date in mask.index:
            active_tickers = universe.get_tickers(date)
            for ticker in available_tickers:
                if ticker in active_tickers:
                    mask.loc[date, ticker] = True
        
        masked_data = price_data.copy()
        for ticker in available_tickers:
            masked_data.loc[~mask[ticker], ticker] = pd.NA
        
        masked_data = masked_data.ffill()
        
        return masked_data
    
    def _save_time_series_data(self, run_id: str, result):
        """Save time-series data from a backtest result."""
        if hasattr(result, 'prices'):
            equity_curve = result.prices.copy()
        else:
            equity_curve = pd.DataFrame()
        
        equity_path = os.path.join(self.results_dir, f"{run_id}_equity.parquet")
        equity_curve.to_parquet(equity_path)
        
        print(f"Saved time-series data to {equity_path}")
    
    def get_run_results(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Get results for a specific backtest run."""
        metadata = self.registry.get_run(run_id)
        if not metadata:
            return None
        
        equity_path = os.path.join(self.results_dir, f"{run_id}_equity.parquet")
        
        result_dict = {"metadata": metadata}
        
        if os.path.exists(equity_path):
            result_dict["equity_curve"] = pd.read_parquet(equity_path)
        
        return result_dict
    
    def get_market_index_data(self, ticker: str, start_date: str, end_date: str) -> Dict[str, Any]:
        """Fetch market index data (like SPY, QQQ) from cache or YF."""
        try:
            start_dt = pd.Timestamp(start_date)
            end_dt = pd.Timestamp(end_date)
            
            df = self.data_manager.fetch_ticker_data(ticker.upper(), start_dt, end_dt)
            
            if df.empty or 'Adj Close' not in df.columns:
                return {"error": f"No data found for benchmark {ticker}"}
            
            series = df['Adj Close']
            # Normalize to 100
            rebased = (series / series.iloc[0]) * 100
            
            # Calculate metrics
            returns = rebased.pct_change().dropna()
            
            import quantstats as qs
            metrics = {
                "cagr": float(qs.stats.cagr(returns)),
                "sharpe": float(qs.stats.sharpe(returns)),
                "max_drawdown": abs(float(qs.stats.max_drawdown(rebased))),
                "total_returns": float((rebased.iloc[-1] / rebased.iloc[0]) - 1),
                "volatility": float(qs.stats.volatility(returns))
            }
            
            return {
                "metadata": {
                    "run_id": f"BENCHMARK_{ticker}",
                    "strategy_name": f"Benchmark: {ticker}",
                    "universe_name": ticker,
                    "start_date": start_date,
                    "end_date": end_date,
                    **metrics
                },
                "equity_curve": [{"date": d.isoformat(), "value": float(v)} for d, v in rebased.items()]
            }
        except Exception as e:
            return {"error": str(e)}

    def get_rolling_metrics(self, run_id: str, window: int = 126) -> Dict[str, Any]:
        """Get rolling Sharpe and Volatility metrics for a specific run."""
        equity_path = os.path.join(self.results_dir, f"{run_id}_equity.parquet")
        if not os.path.exists(equity_path):
            return {"error": f"Run '{run_id}' not found"}
        
        equity_curve = pd.read_parquet(equity_path)
        series = equity_curve.iloc[:, 0]
        
        metrics = self._calculate_rolling_metrics(series, window)
        return {
            "metadata": self.registry.get_run(run_id),
            **metrics
        }

    def _calculate_rolling_metrics(self, series: pd.Series, window: int = 126) -> Dict[str, Any]:
        """Internal helper to calculate rolling metrics from a price series."""
        daily_returns = series.pct_change().dropna()
        rolling_vol = daily_returns.rolling(window=window).std() * (252 ** 0.5)
        rolling_mean_return = daily_returns.rolling(window=window).mean() * 252
        rolling_sharpe = rolling_mean_return / rolling_vol if not rolling_vol.empty else pd.Series()
        
        rolling_metrics_list = []
        all_dates = set(rolling_sharpe.index) | set(rolling_vol.index)
        
        for d in sorted(all_dates):
            sharpe_val = None
            vol_val = None
            
            if d in rolling_sharpe.index and not pd.isna(rolling_sharpe.loc[d]):
                sharpe_val = float(rolling_sharpe.loc[d])
            
            if d in rolling_vol.index and not pd.isna(rolling_vol.loc[d]):
                vol_val = float(rolling_vol.loc[d])
            
            rolling_metrics_list.append({
                "date": d.isoformat() if hasattr(d, 'isoformat') else str(d),
                "sharpe": sharpe_val,
                "volatility": vol_val
            })
        
        consistency_score = 0.0
        valid_sharpe_values = [m['sharpe'] for m in rolling_metrics_list if m['sharpe'] is not None]
        if valid_sharpe_values:
            consistency_score = float(sum(1 for s in valid_sharpe_values if s > 0.5) / len(valid_sharpe_values) * 100)
        
        return {
            "rolling_metrics": rolling_metrics_list,
            "consistency_score": consistency_score,
            "window_days": window
        }

    def get_drawdown_details(self, run_id: str) -> Dict[str, Any]:
        """Get drawdown details for a specific run."""
        try:
            equity_path = os.path.join(self.results_dir, f"{run_id}_equity.parquet")
            if not os.path.exists(equity_path):
                return {"metadata": self.registry.get_run(run_id), "top_5_drawdowns": [], "underwater_equity": []}
            
            equity_curve = pd.read_parquet(equity_path)
            series = equity_curve.iloc[:, 0]
            
            metrics = self._calculate_drawdown_metrics(series)
            return {
                "metadata": self.registry.get_run(run_id),
                **metrics
            }
        except Exception as e:
            return {"metadata": self.registry.get_run(run_id), "error": str(e)}

    def _calculate_drawdown_metrics(self, series: pd.Series) -> Dict[str, Any]:
        """Internal helper to calculate drawdown metrics from a price series."""
        import quantstats as qs
        drawdown_pct = qs.stats.to_drawdown_series(series.pct_change().dropna())
        dd_details = qs.stats.drawdown_details(drawdown_pct)

        if dd_details.empty:
            top_5 = pd.DataFrame(columns=['start', 'valley', 'end', 'depth_percent', 'days_to_recovery'])
        else:
            top_5 = dd_details.nsmallest(5, 'max drawdown')[['start', 'valley', 'end', 'max drawdown', 'days']]
            top_5.columns = ['start', 'valley', 'end', 'depth_percent', 'days_to_recovery']
            top_5['depth_percent'] = top_5['depth_percent'] / 100.0

            for col in ['start', 'valley', 'end']:
                top_5[col] = top_5[col].astype(str)            
        
        underwater = [{"date": d.isoformat() if hasattr(d, 'isoformat') else str(d), "drawdown_percent": float(v)} for d, v in zip(drawdown_pct.index, drawdown_pct.values)]
        
        return {
            "top_5_drawdowns": top_5.to_dict(orient='records'),
            "underwater_equity": underwater
        }

    def get_crisis_metrics(self, run_id: str) -> Dict[str, Any]:
        """Calculate crisis period metrics for stress testing."""
        try:
            equity_path = os.path.join(self.results_dir, f"{run_id}_equity.parquet")
            if not os.path.exists(equity_path):
                return {"error": f"Run '{run_id}' not found"}
            
            equity_curve = pd.read_parquet(equity_path)
            series = equity_curve.iloc[:, 0]
            
            return {
                "metadata": self.registry.get_run(run_id),
                "crisis_periods": self._calculate_crisis_metrics(series)
            }
        except Exception as e:
            return {"metadata": self.registry.get_run(run_id), "error": str(e)}

    def _calculate_crisis_metrics(self, series: pd.Series) -> List[Dict[str, Any]]:
        """Internal helper to calculate crisis metrics from a price series."""
        import quantstats as qs
        crisis_periods = {
            "GFC (2008-2009)": {"start": "2008-01-01", "end": "2009-12-31"},
            "COVID Crash (Feb-Apr 2020)": {"start": "2020-02-01", "end": "2020-04-30"},
            "2022 Inflation/Rate Cycle": {"start": "2022-01-01", "end": "2022-12-31"}
        }

        def safe_float(val):
            import numpy as np
            if pd.isna(val) or np.isinf(val):
                return None
            return float(val)

        crisis_metrics_list = []
        for period_name, dates in crisis_periods.items():
            start_dt = pd.Timestamp(dates["start"])
            end_dt = pd.Timestamp(dates["end"])
            crisis_data = series.loc[start_dt:end_dt]
            
            period_data = {
                "period": period_name,
                "start_date": dates["start"],
                "end_date": dates["end"],
                "total_return": None,
                "cagr": None,
                "max_drawdown": None,
                "sharpe": None
            }

            if len(crisis_data) > 1:
                returns = crisis_data.pct_change().dropna()
                period_data.update({
                    "total_return": safe_float((crisis_data.iloc[-1] / crisis_data.iloc[0]) - 1),
                    "cagr": safe_float(qs.stats.cagr(returns)),
                    "max_drawdown": safe_float(qs.stats.max_drawdown(crisis_data)),
                    "sharpe": safe_float(qs.stats.sharpe(returns))
                })
            
            crisis_metrics_list.append(period_data)
        return crisis_metrics_list

    def get_tail_risk_metrics(self, run_id: str) -> Dict[str, Any]:
        """Calculate tail risk and higher moments statistics."""
        equity_path = os.path.join(self.results_dir, f"{run_id}_equity.parquet")
        if not os.path.exists(equity_path):
            return {"error": f"Run '{run_id}' not found"}
        
        equity_curve = pd.read_parquet(equity_path)
        series = equity_curve.iloc[:, 0]
        
        return {
            "metadata": self.registry.get_run(run_id),
            "tail_risk_metrics": self._calculate_tail_risk_metrics(series)
        }

    def _calculate_tail_risk_metrics(self, series: pd.Series) -> Dict[str, float]:
        """Internal helper to calculate tail risk metrics from a price series."""
        daily_returns = series.pct_change().dropna()
        if daily_returns.empty:
            return {}
            
        var_5percent = float(daily_returns.quantile(0.05))
        var_1percent = float(daily_returns.quantile(0.01))
        cvar_5percent = float(daily_returns[daily_returns <= var_5percent].mean())
        skewness = float(daily_returns.skew())
        kurtosis = float(daily_returns.kurtosis())
        
        return {
            "var_5_percent_daily": var_5percent,
            "var_1_percent_daily": var_1percent,
            "cvar_5_percent_daily": cvar_5percent,
            "skewness": skewness,
            "kurtosis": kurtosis
        }

    def get_expectancy_metrics(self, run_id: str) -> Dict[str, Any]:
        """Calculate expectancy and trade profile metrics."""
        equity_path = os.path.join(self.results_dir, f"{run_id}_equity.parquet")
        if not os.path.exists(equity_path):
            return {"error": f"Run '{run_id}' not found"}
        
        metadata = self.registry.get_run(run_id)
        if not metadata:
            return {"error": f"Run '{run_id}' not found in registry"}
        
        equity_curve = pd.read_parquet(equity_path)
        series = equity_curve.iloc[:, 0]
        
        metrics = self._calculate_expectancy_metrics(series, metadata)
        return {
            "metadata": metadata,
            **metrics
        }

    def _calculate_expectancy_metrics(self, series: pd.Series, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Internal helper to calculate expectancy metrics from a price series."""
        daily_returns = series.pct_change().dropna()
        if daily_returns.empty:
            return {}

        winning_days = daily_returns[daily_returns > 0]
        losing_days = daily_returns[daily_returns < 0]
        
        total_trades = len(daily_returns)
        total_winners = len(winning_days)
        total_losers = len(losing_days)
        
        win_rate = total_winners / total_trades if total_trades > 0 else 0.0
        loss_rate = total_losers / total_trades if total_trades > 0 else 0.0
        
        avg_win = float(winning_days.mean()) if not winning_days.empty else 0.0
        avg_loss = abs(float(losing_days.mean())) if not losing_days.empty else 0.0
        
        expectancy = (win_rate * avg_win) - (loss_rate * avg_loss)
        final_price = series.iloc[-1] if len(series) > 0 else 0
        expectancy_per_trade = expectancy / final_price if final_price != 0 else 0.0
        
        gross_profits = float(winning_days.sum()) if not winning_days.empty else 0
        gross_losses = abs(float(losing_days.sum())) if not losing_days.empty else 0
        profit_factor = float('inf') if gross_losses == 0 and gross_profits > 0 else (gross_profits / gross_losses if gross_losses > 0 else 0.0)
        
        cagr = 0.0
        max_dd = 0.0
        if metadata:
            cagr = metadata.get('metrics', {}).get('cagr', 0) / 100 if 'metrics' in metadata else 0
            max_dd = metadata.get('metrics', {}).get('max_drawdown', 0) / 100 if 'metrics' in metadata else 0
        else:
            import quantstats as qs
            cagr = float(qs.stats.cagr(daily_returns))
            max_dd = float(qs.stats.max_drawdown(series))

        recovery_factor = abs(cagr) / abs(max_dd) if max_dd != 0 else 0.0
        
        best_day = float(daily_returns.max())
        worst_day = float(daily_returns.min())
        
        monthly_returns_series = (1 + daily_returns).resample('M').prod() - 1
        best_month = float(monthly_returns_series.max()) if not monthly_returns_series.empty else 0
        worst_month = float(monthly_returns_series.min()) if not monthly_returns_series.empty else 0
        
        yearly_returns_series = (1 + daily_returns).resample('Y').prod() - 1
        best_year = float(yearly_returns_series.max()) if not yearly_returns_series.empty else 0
        worst_year = float(yearly_returns_series.min()) if not yearly_returns_series.empty else 0
        
        z_score = 0.0
        if total_trades >= 2 and (total_winners + total_losers) > 0:
            n1 = total_winners
            n2 = total_losers
            expected_winners = (n1 * (n1 + n2 + 1)) / (n1 + n2)
            variance = (n1 * n2 * (n1 + n2 + 1)) / ((n1 + n2) ** 2 * (n1 + n2 - 1))
            if variance > 0:
                z_score = (total_winners - expected_winners) / math.sqrt(variance)

        return {
            "expectancy_metrics": {
                "win_rate_percent": win_rate * 100,
                "loss_rate_percent": loss_rate * 100,
                "average_win": avg_win,
                "average_loss": avg_loss,
                "expectancy_daily": expectancy,
                "normalized_expectancy_per_trade": expectancy_per_trade
            },
            "trade_counts": {
                "total_trades": total_trades,
                "total_winners": total_winners,
                "total_losers": total_losers,
                "z_score": z_score
            },
            "trade_profile": {
                "profit_factor": profit_factor,
                "recovery_factor": recovery_factor,
                "best_day_return": best_day,
                "worst_day_return": worst_day,
                "best_month_return": best_month,
                "worst_month_return": worst_month,
                "best_year_return": best_year,
                "worst_year_return": worst_year
            }
        }

    def get_regime_comparison(self, run_id: str, benchmark_ticker: Optional[str] = None) -> Dict[str, Any]:
        """Calculate regime comparison metrics, including capture ratios if benchmark provided."""
        try:
            equity_path = os.path.join(self.results_dir, f"{run_id}_equity.parquet")
            if not os.path.exists(equity_path):
                return {"error": f"Run '{run_id}' not found"}
            
            equity_curve = pd.read_parquet(equity_path)
            series = equity_curve.iloc[:, 0]
            monthly_returns = series.pct_change().resample('M').agg(lambda x: (x + 1).prod() - 1).dropna()
            
            up_months = monthly_returns[monthly_returns >= 0]
            down_months = monthly_returns[monthly_returns < 0]
            
            avg_up_return = float(up_months.mean()) if not up_months.empty else 0
            avg_down_return = float(down_months.mean()) if not down_months.empty else 0
            
            result = {
                "metadata": self.registry.get_run(run_id),
                "regime_comparison": {
                    "avg_return_up_months": avg_up_return,
                    "avg_return_down_months": avg_down_return,
                    "upside_capture": None,
                    "downside_capture": None
                }
            }

            if benchmark_ticker:
                try:
                    # Fetch benchmark data for the same period
                    start_date = series.index[0]
                    end_date = series.index[-1]
                    bench_df = self.data_manager.fetch_ticker_data(benchmark_ticker.upper(), start_date, end_date)
                    
                    if not bench_df.empty:
                        bench_series = bench_df['Adj Close']
                        bench_monthly = bench_series.pct_change().resample('M').agg(lambda x: (x + 1).prod() - 1).dropna()
                        
                        # Align series
                        common_idx = monthly_returns.index.intersection(bench_monthly.index)
                        strat_aligned = monthly_returns.loc[common_idx]
                        bench_aligned = bench_monthly.loc[common_idx]
                        
                        # Upside Capture: Strat return in months where benchmark > 0
                        bench_up = bench_aligned[bench_aligned > 0]
                        if not bench_up.empty:
                            strat_up = strat_aligned.loc[bench_up.index]
                            result["regime_comparison"]["upside_capture"] = float(strat_up.mean() / bench_up.mean())
                        
                        # Downside Capture: Strat return in months where benchmark < 0
                        bench_down = bench_aligned[bench_aligned < 0]
                        if not bench_down.empty:
                            strat_down = strat_aligned.loc[bench_down.index]
                            result["regime_comparison"]["downside_capture"] = float(strat_down.mean() / bench_down.mean())
                except Exception as e:
                    print(f"Error calculating capture ratios: {e}")

            return result
        except Exception as e:
            return {"error": str(e)}

    def get_run_analytics(self, run_id: str) -> Dict[str, Any]:
        """Fetch comprehensive analytics for a specific backtest run."""
        try:
            metadata = self.registry.get_run(run_id)
            if not metadata:
                return {"success": False, "error": f"Run '{run_id}' not found"}
            
            equity_path = os.path.join(self.results_dir, f"{run_id}_equity.parquet")
            if not os.path.exists(equity_path):
                return {"success": False, "error": f"Equity data for '{run_id}' not found"}
            
            equity_curve = pd.read_parquet(equity_path)
            series = equity_curve.iloc[:, 0]
            
            # Use helpers to calculate all sections
            rolling = self._calculate_rolling_metrics(series)
            drawdown = self._calculate_drawdown_metrics(series)
            crisis = self._calculate_crisis_metrics(series)
            tail_risk = self._calculate_tail_risk_metrics(series)
            expectancy = self._calculate_expectancy_metrics(series, metadata)
            
            return {
                "success": True,
                "metadata": metadata,
                "equity_curve": [{"date": d.isoformat(), "value": float(v)} for d, v in series.items()],
                "rolling": rolling,
                "drawdown": drawdown,
                "crisis": {"crisis_periods": crisis},
                "tail_risk": {"tail_risk_metrics": tail_risk},
                "expectancy": expectancy
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_benchmark_analytics(self, ticker: str, start_date: str, end_date: str) -> Dict[str, Any]:
        """Fetch comprehensive analytics for a benchmark ticker in a date range."""
        try:
            start_dt = pd.Timestamp(start_date)
            end_dt = pd.Timestamp(end_date)
            
            df = self.data_manager.fetch_ticker_data(ticker.upper(), start_dt, end_dt)
            if df.empty or 'Adj Close' not in df.columns:
                return {"error": f"No data found for benchmark {ticker}"}
            
            series = df['Adj Close']
            rebased = (series / series.iloc[0]) * 100
            
            # Use helpers to calculate all sections
            rolling = self._calculate_rolling_metrics(rebased)
            drawdown = self._calculate_drawdown_metrics(rebased)
            crisis = self._calculate_crisis_metrics(rebased)
            tail_risk = self._calculate_tail_risk_metrics(rebased)
            expectancy = self._calculate_expectancy_metrics(rebased)
            
            import quantstats as qs
            returns = rebased.pct_change().dropna()
            metadata = {
                "run_id": f"BENCHMARK_{ticker}",
                "strategy_name": f"Benchmark: {ticker}",
                "universe_name": ticker,
                "start_date": start_date,
                "end_date": end_date,
                "cagr": float(qs.stats.cagr(returns)),
                "sharpe": float(qs.stats.sharpe(returns)),
                "max_drawdown": abs(float(qs.stats.max_drawdown(rebased))),
                "total_returns": float((rebased.iloc[-1] / rebased.iloc[0]) - 1),
                "volatility": float(qs.stats.volatility(returns)),
                "description": f"Market Index: {ticker}"
            }
            
            return {
                "success": True,
                "metadata": metadata,
                "equity_curve": [{"date": d.isoformat(), "value": float(v)} for d, v in rebased.items()],
                "rolling": rolling,
                "drawdown": drawdown,
                "crisis": {"crisis_periods": crisis},
                "tail_risk": {"tail_risk_metrics": tail_risk},
                "expectancy": expectancy,
                "regime_comparison": {
                    "avg_return_up_months": 0, # Placeholders for now
                    "avg_return_down_months": 0
                }
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def list_runs(self, 
                  limit: int = 100,
                  strategy_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """List all backtest runs."""
        return self.registry.list_runs(limit=limit, strategy_name=strategy_name)
