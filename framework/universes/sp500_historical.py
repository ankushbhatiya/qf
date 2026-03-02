"""
SP500 Historical Universe - Point-in-Time S&P 500 constituents.
"""

import pandas as pd
from typing import List, Optional, Tuple
import os
from pathlib import Path

from .base import BaseUniverse


class SP500Historical(BaseUniverse):
    """
    S&P 500 Historical Universe using GitHub-sourced CSV data.
    
    Implements survivorship-bias-free logic by providing point-in-time membership.
    
    Data source: https://github.com/fja05680/sp500
    """
    
    def __init__(self, 
                 data_dir: Optional[str] = None,
                 refresh: bool = False):
        """
        Initialize the SP500Historical universe.
        """
        self._name = "SP500Historical"
        
        # Set up data directory
        if data_dir is None:
            from ..config import get_config
            data_dir = str(get_config().data_dir / "sp500")
        self.data_dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
        
        # Data file path
        self._constituents_file = os.path.join(data_dir, "sp500_historical.csv")
        
        # Load or download data
        if refresh or not os.path.exists(self._constituents_file):
            self._download_data()
        
        # All tickers will be populated on first call to get_tickers
        self._all_tickers: List[str] = []
        self._date_range = (pd.Timestamp("2010-01-01"), pd.Timestamp.today())
    
    def _download_data(self):
        """Download S&P 500 historical data from the requested GitHub repository."""
        import requests
        
        # Reference URL: https://github.com/fja05680/sp500
        url = "https://raw.githubusercontent.com/fja05680/sp500/master/S%26P%20500%20Historical%20Components%20%26%20Changes.csv"
        
        print(f"Downloading historical universe data from {url}...")
        response = requests.get(url)
        response.raise_for_status()
        
        with open(self._constituents_file, "w") as f:
            f.write(response.text)
        
        print(f"Successfully downloaded universe data to {self._constituents_file}")
    
    def get_tickers(self, date: pd.Timestamp) -> List[str]:
        """
        Get Point-in-Time constituents from the CSV.
        """
        # Load data if not already loaded (caching in memory for performance)
        if not hasattr(self, '_universe_cache'):
            try:
                # The file has columns: date, tickers
                # tickers are comma separated
                df = pd.read_csv(self._constituents_file)
                # Some files use 'Date' and 'Tickers' instead of 'date' and 'tickers'
                if 'date' not in df.columns and 'Date' in df.columns:
                    df = df.rename(columns={'Date': 'date'})
                if 'tickers' not in df.columns and 'Tickers' in df.columns:
                    df = df.rename(columns={'Tickers': 'tickers'})
                
                df['date'] = pd.to_datetime(df['date'])
                self._universe_cache = df.sort_values('date')
                
                # Update all_tickers set
                all_symbols = set()
                for t_str in self._universe_cache['tickers']:
                    if isinstance(t_str, str):
                        all_symbols.update(t_str.split(','))
                self._all_tickers = sorted(list(all_symbols))
            except Exception as e:
                print(f"Error loading universe data: {e}")
                return []

        # Find the latest date in the cache that is <= target date
        valid_rows = self._universe_cache[self._universe_cache['date'] <= date]
        
        if valid_rows.empty:
            # If date is before first record, use the first record
            tickers_str = self._universe_cache.iloc[0]['tickers']
        else:
            tickers_str = valid_rows.iloc[-1]['tickers']
            
        if not isinstance(tickers_str, str):
            return []
            
        return sorted([t.strip() for t in tickers_str.split(',') if t.strip()])
    
    def get_all_tickers(self) -> List[str]:
        """Get all tickers that have ever been part of the S&P 500."""
        if not self._all_tickers:
            # Trigger loading
            self.get_tickers(pd.Timestamp.today())
        return self._all_tickers
    
    def get_date_range(self) -> Tuple[pd.Timestamp, pd.Timestamp]:
        """Get the overall date range covered by this universe."""
        return self._date_range
    
    def get_name(self) -> str:
        """Get a unique name for this universe."""
        return self._name
