"""
Base Universe Module - Abstract base class for universe implementations.
"""

from abc import ABC, abstractmethod
from typing import List, Optional
import pandas as pd


class BaseUniverse(ABC):
    """
    Abstract base class for all universe implementations.
    
    A universe defines which assets are eligible for trading at any point in time.
    Implements survivorship-bias-free logic by providing point-in-time membership.
    """
    
    @abstractmethod
    def get_tickers(self, date: pd.Timestamp) -> List[str]:
        """
        Get the list of tickers that are part of the universe on a given date.
        
        Args:
            date: The date to check universe membership
        
        Returns:
            List of ticker symbols active on this date
        """
        pass
    
    @abstractmethod
    def get_all_tickers(self) -> List[str]:
        """
        Get all tickers that have ever been part of this universe.
        
        Returns:
            List of all unique ticker symbols
        """
        pass
    
    @abstractmethod
    def get_date_range(self) -> tuple[pd.Timestamp, pd.Timestamp]:
        """
        Get the overall date range covered by this universe.
        
        Returns:
            Tuple of (start_date, end_date)
        """
        pass
    
    @abstractmethod
    def get_name(self) -> str:
        """
        Get a unique name for this universe.
        
        Returns:
            Universe identifier string
        """
        pass
