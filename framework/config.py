"""
Configuration module for QuantFramework.
Provides centralized configuration management using environment variables and optional config file.
"""

import os
from pathlib import Path


class Config:
    """Configuration class for QuantFramework."""
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        # Get project root directory
        # Try to find it by looking for ARCHITECTURE.md or IMPLEMENTATION_PLAN.md
        current_file = Path(__file__).resolve()
        
        # Search up the directory tree for the project root
        self.project_root = current_file.parent
        while str(self.project_root) != str(self.project_root.parent):
            if (self.project_root / "ARCHITECTURE.md").exists():
                break
            self.project_root = self.project_root.parent
        
        # Default paths
        self._data_dir = os.environ.get("QF_DATA_DIR", self.project_root / "data")
        self._results_dir = os.environ.get("QF_RESULTS_DIR", self.project_root / "results")
        self._db_path = os.environ.get("QF_DB_PATH", str(self.project_root / "results" / "results.db"))
        
        # Ensure directories exist
        Path(self._data_dir).mkdir(parents=True, exist_ok=True)
        Path(self._results_dir).mkdir(parents=True, exist_ok=True)
        
        self._initialized = True
    
    @property
    def data_dir(self) -> Path:
        """Directory for cached price data."""
        return Path(self._data_dir)
    
    @property
    def results_dir(self) -> Path:
        """Directory for backtest results."""
        return Path(self._results_dir)
    
    @property
    def db_path(self) -> str:
        """Path to the SQLite database."""
        return self._db_path
    
    @classmethod
    def get(cls) -> "Config":
        """Get the singleton Config instance."""
        if cls._instance is None:
            cls()
        return cls._instance


# Convenience function for quick access
def get_config() -> Config:
    """Get the configuration instance."""
    return Config.get()


# Global config instance
config = get_config()

# To use custom paths, set environment variables before importing:
# export QF_DATA_DIR=/custom/path/to/data
# export QF_RESULTS_DIR=/custom/path/to/results
# export QF_DB_PATH=/custom/path/to/database.db

# Or modify the default values above in this file
