"""
Static Universe - Fixed list of tickers for benchmarking.
"""

from typing import List, Tuple

import pandas as pd

from .base import BaseUniverse


class StaticUniverse(BaseUniverse):
    """
    Static universe with a fixed list of tickers.
    
    Useful for benchmarking or when you want to test with a small,
    known set of assets without the complexity of historical changes.
    """
    
    def __init__(self, 
                 tickers: List[str],
                 name: str = "StaticUniverse",
                 start_date: str = "2010-01-01"):
        """
        Initialize a static universe.
        
        Args:
            tickers: List of ticker symbols to include
            name: Unique identifier for this universe
            start_date: Start date for the data range
        """
        self._tickers = sorted([t.upper() for t in tickers])
        self._name = name
        self._start_date = pd.Timestamp(start_date)
        self._end_date = pd.Timestamp.today()
    
    def get_tickers(self, date: pd.Timestamp) -> List[str]:
        """
        Get the list of tickers (always returns all tickers for static universe).
        
        Args:
            date: The date to check universe membership
        
        Returns:
            List of ticker symbols (all tickers in static universe)
        """
        return self._tickers
    
    def get_all_tickers(self) -> List[str]:
        """Get all tickers in this static universe."""
        return self._tickers
    
    def get_date_range(self) -> Tuple[pd.Timestamp, pd.Timestamp]:
        """Get the date range for this universe."""
        return (self._start_date, self._end_date)
    
    def get_name(self) -> str:
        """Get a unique name for this universe."""
        return self._name
