"""
QuantFramework API - REST API for backtesting and analytics.
"""

from fastapi import FastAPI, Body
from starlette.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional, Dict, Any
import pandas as pd
import json

from framework.core.orchestrator import Orchestrator
from framework.core.strategy_factory import StrategyFactory
from framework.universes import SP500Historical, StaticUniverse

app = FastAPI(
    title="QuantFramework API",
    description="Backend API for momentum backtesting system",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": "QuantFramework API",
        "version": "1.0.0",
        "description": "Backend API for momentum backtesting system",
        "endpoints": [
            {"path": "/api/runs", "method": "GET", "description": "List all backtest runs"},
            {"path": "/api/runs/{run_id}", "method": "GET", "description": "Get specific run details"},
            {"path": "/api/runs/{run_id}/timeseries", "method": "GET", "description": "Get time series data for a run"},
            {"path": "/api/runs/{run_id}/rolling", "method": "GET", "description": "Get rolling Sharpe and Volatility metrics"},
            {"path": "/api/runs/{run_id}/drawdown", "method": "GET", "description": "Get drawdown details"},
            {"path": "/api/runs/{run_id}/expectancy", "method": "GET", "description": "Get expectancy and trade profile metrics"},
            {"path": "/api/universes", "method": "GET", "description": "List available universes"},
            {"path": "/api/strategies", "method": "GET", "description": "List available strategies"}
        ]
    }


@app.get("/api/strategies")
async def list_strategies():
    """
    Get all available trading strategies.
    
    Returns:
        List of strategies with their parameters.
    """
    factory = StrategyFactory()
    return factory.list_strategies()


@app.get("/api/universes")
async def list_universes():
    """
    Get all available universes.
    
    Returns:
        List of universes with descriptions.
    """
    return [
        {
            "name": "SP500Historical",
            "description": "S&P 500 index with historical composition"
        },
        {
            "name": "StaticUniverse",
            "description": "Static list of tickers specified in parameters"
        }
    ]


@app.get("/api/runs")
async def list_runs(limit: int = 100, strategy_name: Optional[str] = None):
    """
    List all backtest runs.
    
    Args:
        limit: Maximum number of runs to return
        strategy_name: Optional filter by strategy name
    
    Returns:
        List of run metadata.
    """
    orchestrator = Orchestrator()
    return orchestrator.list_runs(limit=limit, strategy_name=strategy_name)


@app.get("/api/runs/{run_id}")
async def get_run(run_id: str):
    """
    Get details for a specific backtest run.
    
    Args:
        run_id: The unique identifier of the run
    
    Returns:
        Run metadata and time-series data.
    """
    orchestrator = Orchestrator()
    result = orchestrator.get_run_results(run_id)
    
    if not result:
        return JSONResponse(
            status_code=404,
            content={"success": False, "error": f"Run '{run_id}' not found"}
        )
    
    return result


@app.get("/api/runs/{run_id}/analytics")
async def get_run_analytics(run_id: str):
    """
    Get comprehensive analytics for a specific backtest run.
    """
    try:
        orchestrator = Orchestrator()
        result = orchestrator.get_run_analytics(run_id)
        
        if "error" in result and not result.get("success", True):
            return JSONResponse(
                status_code=404,
                content={"success": False, "error": result["error"]}
            )
        
        return result
        
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.get("/api/benchmark/{ticker}")
async def get_benchmark_analytics(ticker: str, start_date: str, end_date: str):
    """
    Get comprehensive analytics for a market benchmark (e.g. SPY, QQQ).
    """
    try:
        orchestrator = Orchestrator()
        result = orchestrator.get_benchmark_analytics(ticker, start_date, end_date)
        
        if "error" in result and not result.get("success", True):
            return JSONResponse(
                status_code=404,
                content={"success": False, "error": result["error"]}
            )
        
        return result
        
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.get("/api/runs/{run_id}/timeseries")
async def get_timeseries(run_id: str):
    """
    Get time series data for a specific backtest run.
    
    Args:
        run_id: The unique identifier of the run
    
    Returns:
        Time series equity curve data as JSON.
    """
    try:
        orchestrator = Orchestrator()
        result = orchestrator.get_run_results(run_id)
        
        if not result:
            return JSONResponse(
                status_code=404,
                content={"success": False, "error": f"Run '{run_id}' not found"}
            )
        
        equity_curve = result.get("equity_curve")
        if equity_curve is not None and not equity_curve.empty:
            equity_df = equity_curve.reset_index()
            # Handle potential different column names after reset_index
            date_col = 'date' if 'date' in equity_df.columns else 'index'
            val_col = equity_df.columns[1] if len(equity_df.columns) > 1 else equity_df.columns[0]
            
            # Standardize column names for the frontend
            equity_df = equity_df.rename(columns={date_col: 'date', val_col: 'value'})
            equity_df['date'] = pd.to_datetime(equity_df['date']).dt.strftime('%Y-%m-%dT%H:%M:%S')
            timeseries_data = json.loads(equity_df[['date', 'value']].to_json(orient='records'))
        else:
            timeseries_data = []
        
        return JSONResponse(content={
            "run_id": run_id,
            "data": timeseries_data,
            "count": len(timeseries_data)
        })
        
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.get("/api/runs/{run_id}/rolling")
async def get_rolling_metrics(run_id: str, window: int = 126):
    """
    Get rolling Sharpe and Volatility metrics for a specific run.
    
    Args:
        run_id: The unique identifier of the run
        window: Rolling window size in days (default: 126)
    
    Returns:
        Rolling metrics and consistency score.
    """
    try:
        orchestrator = Orchestrator()
        result = orchestrator.get_rolling_metrics(run_id, window)
        
        if "error" in result:
            return JSONResponse(
                status_code=404,
                content={"success": False, "error": result["error"]}
            )
        
        return JSONResponse(content={
            "success": True,
            **result
        })
        
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.get("/api/runs/{run_id}/drawdown")
async def get_drawdown_details(run_id: str):
    """
    Get drawdown details for a specific run.
    
    Args:
        run_id: The unique identifier of the run
    
    Returns:
        Top 5 drawdown events and underwater equity data.
    """
    try:
        orchestrator = Orchestrator()
        result = orchestrator.get_drawdown_details(run_id)
        
        if "error" in result:
            return JSONResponse(
                status_code=404,
                content={"success": False, "error": result["error"]}
            )
        
        return JSONResponse(content={
            "success": True,
            **result
        })
        
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.get("/api/runs/{run_id}/crisis")
async def get_crisis_metrics(run_id: str):
    """
    Get crisis period metrics for stress testing.
    
    Args:
        run_id: The unique identifier of the run
    
    Returns:
        Performance metrics during GFC, COVID, and 2022 crisis periods.
    """
    try:
        orchestrator = Orchestrator()
        result = orchestrator.get_crisis_metrics(run_id)
        
        if "error" in result:
            return JSONResponse(
                status_code=404,
                content={"success": False, "error": result["error"]}
            )
        
        return JSONResponse(content={
            "success": True,
            **result
        })
        
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.get("/api/runs/{run_id}/regime")
async def get_regime_comparison(run_id: str, benchmark: Optional[str] = None):
    """
    Get regime comparison metrics (up vs down months).
    
    Args:
        run_id: The unique identifier of the run
        benchmark: Optional benchmark ticker for capture ratios
    
    Returns:
        Regime comparison and capture ratio metrics.
    """
    try:
        orchestrator = Orchestrator()
        result = orchestrator.get_regime_comparison(run_id, benchmark)
        
        if "error" in result:
            return JSONResponse(
                status_code=404,
                content={"success": False, "error": result["error"]}
            )
        
        return JSONResponse(content={
            "success": True,
            **result
        })
        
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.get("/api/runs/{run_id}/tail-risk")
async def get_tail_risk_metrics(run_id: str):
    """
    Get tail risk and higher moments statistics.
    
    Args:
        run_id: The unique identifier of the run
    
    Returns:
        VaR, CVaR, Skewness, and Kurtosis metrics.
    """
    try:
        orchestrator = Orchestrator()
        result = orchestrator.get_tail_risk_metrics(run_id)
        
        if "error" in result:
            return JSONResponse(
                status_code=404,
                content={"success": False, "error": result["error"]}
            )
        
        return JSONResponse(content={
            "success": True,
            **result
        })
        
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


@app.get("/api/runs/{run_id}/expectancy")
async def get_expectancy_metrics(run_id: str):
    """
    Get expectancy and trade profile metrics.
    
    Args:
        run_id: The unique identifier of the run
    
    Returns:
        Expectancy metrics (win rate, avg win/loss, profit factor, recovery factor,
        best/worst returns by day/month/year).
    """
    try:
        orchestrator = Orchestrator()
        result = orchestrator.get_expectancy_metrics(run_id)
        
        if "error" in result:
            return JSONResponse(
                status_code=404,
                content={"success": False, "error": result["error"]}
            )
        
        return JSONResponse(content={
            "success": True,
            **result
        })
        
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"success": False, "error": str(e)}
        )


from pydantic import BaseModel


class BacktestRequest(BaseModel):
    """Request model for running a backtest."""
    strategy_name: str
    universe_name: str
    start_date: str
    end_date: str
    universe_params: Optional[Dict[str, Any]] = None
    strategy_params: Optional[Dict[str, Any]] = None


@app.post("/api/backtest")
async def run_backtest(
    strategy_name: str,
    universe_name: str,
    start_date: str,
    end_date: str,
    universe_params: Optional[Dict[str, Any]] = None,
    strategy_params: Optional[Dict[str, Any]] = None
):
    """
    Run a new backtest.
    
    Args:
        request: Backtest configuration parameters in body (optional if query params provided)
        strategy_name: Strategy name (query param fallback)
        universe_name: Universe name (query param fallback)
        start_date: Start date (query param fallback)
        end_date: End date (query param fallback)
        
    Returns:
        Run ID and backtest metrics
    """
    try:
        orchestrator = Orchestrator()
        
        # Use query params directly (FastAPI will parse them)
        actual_universe_params = universe_params or {}
        actual_strategy_params = strategy_params or {}
        
        result = orchestrator.run_backtest(
            universe_name=universe_name,
            strategy_name=strategy_name,
            start_date=start_date,
            end_date=end_date,
            universe_params=actual_universe_params,
            strategy_params=actual_strategy_params
        )
        
        return {
            "success": True,
            "run_id": result["run_id"],
            "metrics": result["metrics"]
        }
        
    except Exception as e:
        return JSONResponse(
            status_code=400,
            content={"success": False, "error": str(e)}
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
