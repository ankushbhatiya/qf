"""
Configuration module for QuantFramework.
Provides centralized configuration management using environment variables and optional config file.

Usage:
    # Option 1: Set environment variables before importing (recommended for docker/containers)
    # export QF_DATA_DIR=/custom/path/to/data
    # export QF_RESULTS_DIR=/custom/path/to/results
    
    # Option 2: Configure programmatically at runtime
    from framework.config import get_config
    config = get_config()
    config.set_data_dir("/path/to/data")
    config.set_results_dir("/path/to/results")

Note: The database is always stored at <results_dir>/results.db
"""

import os
from pathlib import Path
from typing import Union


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
        
        # Default paths from environment variables or use project-relative defaults
        data_dir_default = os.environ.get("QF_DATA_DIR")
        results_dir_default = os.environ.get("QF_RESULTS_DIR")
        
        # Store raw values (may be Path objects or strings)
        self._data_dir_raw = data_dir_default if data_dir_default else self.project_root / "data"
        self._results_dir_raw = results_dir_default if results_dir_default else self.project_root / "results"
        
        # Ensure directories exist
        Path(self._data_dir_raw).mkdir(parents=True, exist_ok=True)
        Path(self._results_dir_raw).mkdir(parents=True, exist_ok=True)
        
        self._initialized = True
    
    @property
    def data_dir(self) -> Path:
        """Directory for cached price data."""
        return Path(self._data_dir_raw)
    
    @property
    def results_dir(self) -> Path:
        """Directory for backtest results."""
        return Path(self._results_dir_raw)
    
    @property
    def db_path(self) -> str:
        """Path to the SQLite database (always results_dir/results.db)."""
        return str(self.results_dir / "results.db")
    
    def set_data_dir(self, path: Union[str, Path]) -> None:
        """
        Set the data directory path.
        
        Args:
            path: The new data directory path (string or Path object)
        """
        self._data_dir_raw = Path(path)
        self._data_dir_raw.mkdir(parents=True, exist_ok=True)
    
    def set_results_dir(self, path: Union[str, Path]) -> None:
        """
        Set the results directory path.
        
        Note: This also changes db_path to <results_dir>/results.db
        
        Args:
            path: The new results directory path (string or Path object)
        """
        self._results_dir_raw = Path(path)
        self._results_dir_raw.mkdir(parents=True, exist_ok=True)
    
    @classmethod
    def get(cls) -> "Config":
        """Get the singleton Config instance."""
        if cls._instance is None:
            cls()
        # After calling cls(), _instance will be set
        assert cls._instance is not None, "Failed to create Config instance"
        return cls._instance
    
    @classmethod
    def reset_instance(cls) -> "Config":
        """
        Reset the singleton instance. Useful for testing or reconfiguring.
        
        Note: This will cause a new Config instance to be created on next get_config() call.
        
        Returns:
            The new Config instance.
        """
        cls._instance = None
        return cls()


# Convenience function for quick access
def get_config() -> Config:
    """Get the configuration instance."""
    return Config.get()


# Global config instance - lazy initialization to allow env vars to be set first
# For backward compatibility - accessing this will initialize the config via proxy

class _ConfigProxy:
    """Proxy object for lazy loading the config singleton."""
    def __getattr__(self, name: str):
        return getattr(get_config(), name)
    
    def __setattr__(self, name: str, value):
        if name.startswith('_'):
            object.__setattr__(self, name, value)
        else:
            setattr(get_config(), name, value)


# This provides backward compatibility for `from framework.config import config`
config: Config = _ConfigProxy()  # type: ignore[assignment]
