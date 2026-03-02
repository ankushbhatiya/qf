"""
Strategy Factory Module - Dynamic strategy discovery and loading.
"""

import importlib
import os
from pathlib import Path
from typing import Dict, Any, Optional, List


class StrategyFactory:
    """
    Factory for dynamically discovering and instantiating strategies.
    
    Uses Python introspection to scan the strategies directory and
    automatically register strategy classes for use in the framework.
    """
    
    def __init__(self, strategies_dir: Optional[str] = None):
        if strategies_dir is None:
            strategies_dir = str(Path(__file__).parent.parent / "strategies")
        self.strategies_dir = Path(strategies_dir)
        
        self._registered_strategies: Dict[str, type] = {}
        self._discover_strategies()
    
    def _discover_strategies(self):
        """Discover all strategy classes in the strategies directory."""
        # Import default strategies first
        try:
            from ..strategies import momentum
        except ImportError:
            import sys
            sys.path.insert(0, str(Path(__file__).parent.parent))
            from strategies import momentum
        
        for filename in os.listdir(self.strategies_dir):
            if filename.endswith(".py") and not filename.startswith("_"):
                module_name = filename[:-3]
                
                try:
                    module_path = f"framework.strategies.{module_name}"
                    module = importlib.import_module(module_path)
                    
                    # Find classes with the expected strategy interface
                    for attr_name in dir(module):
                        attr = getattr(module, attr_name)
                        
                        # Check if it's a class with required methods
                        if (isinstance(attr, type) and 
                            hasattr(attr, 'get_name') and
                            hasattr(attr, 'get_parameters') and
                            hasattr(attr, 'build_strategy')):
                            
                            self._registered_strategies[attr.__name__] = attr
                            
                except Exception as e:
                    print(f"Warning: Failed to load strategy module {module_name}: {e}")
    
    def get_available_strategies(self) -> Dict[str, type]:
        """Get dictionary of all registered strategy classes."""
        return self._registered_strategies.copy()
    
    def list_strategies(self) -> List[Dict[str, Any]]:
        """
        Get list of all strategies with their parameters.
        
        Returns:
            List of dictionaries containing strategy name and parameters.
        """
        from typing import List
        strategies = []
        for name, cls in self._registered_strategies.items():
            try:
                params = self.get_strategy_parameters(name)
                strategies.append({
                    "name": name,
                    "parameters": params
                })
            except Exception:
                # If we can't get parameters, return empty dict
                strategies.append({
                    "name": name,
                    "parameters": {}
                })
        return strategies
    
    def create_strategy(self, 
                        strategy_name: str,
                        **params) -> Any:
        """
        Create an instance of a strategy by name.
        
        Args:
            strategy_name: Name of the strategy class
            **params: Parameters to pass to the strategy constructor
        
        Returns:
            Instantiated strategy object
        """
        if strategy_name not in self._registered_strategies:
            raise ValueError(
                f"Strategy '{strategy_name}' not found. "
                f"Available strategies: {list(self._registered_strategies.keys())}"
            )
        
        # Get the class and instantiate with parameters
        strategy_class = self._registered_strategies[strategy_name]
        
        # Filter params to only include valid constructor arguments
        import inspect
        sig = inspect.signature(strategy_class.__init__)
        valid_params = {k: v for k, v in params.items() if k in sig.parameters}
        
        return strategy_class(**valid_params)
    
    def create_strategy_from_dict(self, 
                                  config: Dict[str, Any]) -> Any:
        """
        Create a strategy from a configuration dictionary.
        
        Args:
            config: Dictionary with 'name' key and strategy parameters
        
        Returns:
            Instantiated strategy object
        """
        if "name" not in config:
            raise ValueError("Configuration must include 'name' key")
        
        strategy_name = config["name"]
        params = {k: v for k, v in config.items() if k != "name"}
        
        return self.create_strategy(strategy_name, **params)
    
    def get_strategy_parameters(self, 
                                strategy_name: str) -> Dict[str, Any]:
        """
        Get the default parameters for a strategy.
        
        Args:
            strategy_name: Name of the strategy
        
        Returns:
            Dictionary of parameter name -> default value
        """
        if strategy_name not in self._registered_strategies:
            raise ValueError(f"Strategy '{strategy_name}' not found")
        
        # Create instance with defaults and get parameters
        strategy_class = self._registered_strategies[strategy_name]
        try:
            instance = strategy_class()
            return instance.get_parameters()
        except Exception:
            import inspect
            sig = inspect.signature(strategy_class.__init__)
            
            params = {}
            for name, param in sig.parameters.items():
                if name != "self" and param.default != inspect.Parameter.empty:
                    params[name] = param.default
            
            return params
