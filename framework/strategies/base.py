"""
Base Strategy Module - Abstract base class for strategy implementations.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List
import bt


class BaseStrategy(ABC):
    """
    Abstract base class for all strategy implementations.
    
    Wraps the bt (Backtest) library logic into modular classes that can be
    dynamically discovered and configured.
    """
    
    @abstractmethod
    def get_name(self) -> str:
        """
        Get a unique name for this strategy.
        
        Returns:
            Strategy identifier string
        """
        pass
    
    @abstractmethod
    def get_parameters(self) -> Dict[str, Any]:
        """
        Get the strategy parameters and their default values.
        
        Used by the UI to generate configuration forms dynamically.
        
        Returns:
            Dictionary of parameter name -> default value
        """
        pass
    
    @abstractmethod
    def build_strategy(self) -> bt.Strategy:
        """
        Build and return the bt.Strategy object with all components.
        
        This method should construct the full strategy tree including:
        - Rebalancing logic
        - Position sizing
        - Any filters or conditions
        
        Returns:
            bt.Strategy object ready to be used in a backtest
        """
        pass
    
    @abstractmethod
    def validate_parameters(self, params: Dict[str, Any]) -> bool:
        """
        Validate that the provided parameters are valid for this strategy.
        
        Args:
            params: Dictionary of parameter values to validate
        
        Returns:
            True if valid, raises ValueError otherwise
        """
        pass
