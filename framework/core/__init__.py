"""
Core module for QuantFramework.
"""

from .registry import ResultRegistry
from .data_manager import DataManager
from .strategy_factory import StrategyFactory
from .orchestrator import Orchestrator
from .analytics import ComparisonEngine

__all__ = ["ResultRegistry", "DataManager", "StrategyFactory", "Orchestrator", "ComparisonEngine"]

# Also expose the config at module level if available
try:
    from ..config import get_config, config
    __all__.extend(["get_config", "config"])
except ImportError:
    pass
