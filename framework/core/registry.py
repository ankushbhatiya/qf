"""
Result Registry Module - SQLite-based persistence for backtest metadata.
"""

import sqlite3
from datetime import datetime
from typing import Optional, Dict, Any, List
from pathlib import Path

# Import config for database path
from ..config import get_config


class ResultRegistry:
    """
    Manages persistent storage of backtest results using SQLite.
    
    Stores metadata about each run including strategy name, parameters,
    and performance metrics. Actual time-series data is stored in Parquet files.
    """
    
    def __init__(self, db_path: Optional[str] = None):
        """Initialize the registry with a database path."""
        if db_path is None:
            config = get_config()
            db_path = getattr(config, 'db_path', 'results/results.db')
        self.db_path = db_path
        self._create_tables()
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get a new database connection with row factory."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn
    
    def _create_tables(self):
        """Create the results table if it doesn't exist."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS backtest_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT UNIQUE NOT NULL,
                strategy_name TEXT NOT NULL,
                universe_name TEXT NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                parameters TEXT NOT NULL,
                cagr REAL,
                sharpe REAL,
                max_drawdown REAL,
                total_returns REAL,
                volatility REAL,
                description TEXT,
                created_at TEXT NOT NULL
            )
        """)
        conn.commit()
        conn.close()
    
    def save_run(self, 
                 run_id: str,
                 strategy_name: str,
                 universe_name: str,
                 start_date: str,
                 end_date: str,
                 parameters: Dict[str, Any],
                 metrics: Optional[Dict[str, float]] = None,
                 description: Optional[str] = None) -> int:
        """
        Save a backtest run's metadata to the database.
        
        Args:
            run_id: Unique identifier for this run
            strategy_name: Name of the strategy used
            universe_name: Name of the universe used
            start_date: Backtest start date (ISO format)
            end_date: Backtest end date (ISO format)
            parameters: Strategy parameters as dict
            metrics: Optional performance metrics (CAGR, Sharpe, etc.)
            description: Human-readable description of this run
        
        Returns:
            The ID of the inserted row
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        parameters_json = str(parameters) if parameters else "{}"
        metrics = metrics or {}
        
        cursor.execute("""
            INSERT OR REPLACE INTO backtest_runs 
            (run_id, strategy_name, universe_name, start_date, end_date, 
             parameters, cagr, sharpe, max_drawdown, total_returns, volatility, description, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            run_id,
            strategy_name,
            universe_name,
            start_date,
            end_date,
            parameters_json,
            metrics.get("cagr"),
            metrics.get("sharpe"),
            metrics.get("max_drawdown"),
            metrics.get("total_returns"),
            metrics.get("volatility"),
            description or "",
            datetime.now().isoformat()
        ))
        
        run_id_result = cursor.lastrowid if cursor.lastrowid else -1
        conn.commit()
        conn.close()
        
        return run_id_result
    
    def get_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a specific backtest run by ID."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM backtest_runs WHERE run_id = ?", (run_id,)
        )
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return dict(row)
        return None
    
    def list_runs(self, 
                  limit: int = 100, 
                  offset: int = 0,
                  strategy_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        List backtest runs with optional filtering.
        
        Args:
            limit: Maximum number of results
            offset: Offset for pagination
            strategy_name: Filter by strategy name (optional)
        
        Returns:
            List of run metadata dictionaries
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        if strategy_name:
            cursor.execute(
                """SELECT * FROM backtest_runs 
                   WHERE strategy_name = ? 
                   ORDER BY created_at DESC LIMIT ? OFFSET ?""",
                (strategy_name, limit, offset)
            )
        else:
            cursor.execute(
                "SELECT * FROM backtest_runs ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (limit, offset)
            )
        
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def delete_run(self, run_id: str) -> bool:
        """Delete a specific backtest run by ID."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM backtest_runs WHERE run_id = ?", (run_id,))
        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()
        return deleted
    
    def get_all_strategies(self) -> List[str]:
        """Get list of all unique strategy names used."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT strategy_name FROM backtest_runs")
        rows = cursor.fetchall()
        conn.close()
        return [row["strategy_name"] for row in rows]
    
    def get_all_universes(self) -> List[str]:
        """Get list of all unique universe names used."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT universe_name FROM backtest_runs")
        rows = cursor.fetchall()
        conn.close()
        return [row["universe_name"] for row in rows]
