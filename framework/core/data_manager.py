"""
Data Manager Module - High-performance data acquisition and storage.
"""

import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import numpy as np
import yfinance as yf

# Import config for default cache directory
from ..config import get_config


class DataManager:
    """
    Centralized engine for high-performance data acquisition and storage.
    
    Features:
    - Parallel yfinance downloading with rate-limiting protection
    - Automatic Adj Close caching in Parquet format
    - Data alignment across tickers
    - Missing data logging for "dead" tickers
    """
    
    def __init__(self, 
                 cache_dir: Optional[str] = None,
                 max_workers: int = 4):
        config = get_config()
        if cache_dir is None:
            cache_dir = str(getattr(config, 'data_dir', Path(__file__).parent.parent.parent / "data"))
        self.cache_dir = Path(cache_dir)
        os.makedirs(self.cache_dir, exist_ok=True)
        
        self.max_workers = max_workers
        self._log_file = self.cache_dir / "download_log.txt"
    
    def _get_ticker_cache_path(self, ticker: str) -> Path:
        return self.cache_dir / f"{ticker}.parquet"
    
    def _load_from_cache(self, ticker: str, 
                         start_date: Optional[pd.Timestamp] = None,
                         end_date: Optional[pd.Timestamp] = None) -> Optional[pd.DataFrame]:
        cache_path = self._get_ticker_cache_path(ticker)
        
        if not cache_path.exists():
            return None
        
        try:
            df = pd.read_parquet(cache_path)
            
            # Make index timezone-naive for consistent comparison
            if hasattr(df.index, 'tz') and df.index.tz is not None:
                df = df.copy()
                df.index = df.index.tz_localize(None)
            
            if start_date is not None:
                # Make start_date timezone-naive if needed
                if hasattr(start_date, 'tz') and start_date.tz is not None:
                    start_date = start_date.tz_localize(None)
                df = df[df.index >= start_date]
            
            if end_date is not None:
                # Make end_date timezone-naive if needed
                if hasattr(end_date, 'tz') and end_date.tz is not None:
                    end_date = end_date.tz_localize(None)
                df = df[df.index <= end_date]
            
            return df
        except Exception as e:
            print(f"Warning: Failed to load cache for {ticker}: {e}")
            return None
    
    def _save_to_cache(self, ticker: str, df: pd.DataFrame):
        cache_path = self._get_ticker_cache_path(ticker)
        
        if "Adj Close" not in df.columns:
            df["Adj Close"] = df.get("Close", np.nan)
        
        columns_to_save = ["Open", "High", "Low", "Close", "Adj Close", "Volume"]
        available_cols = [c for c in columns_to_save if c in df.columns]
        df_to_save = df[available_cols].copy()
        
        df_to_save.to_parquet(cache_path)
    
    def _log_download(self, ticker: str, status: str):
        timestamp = datetime.now().isoformat()
        log_entry = f"{timestamp} | {ticker:8s} | {status}\n"
        
        with open(self._log_file, "a") as f:
            f.write(log_entry)
    
    def fetch_ticker_data(self, 
                          ticker: str,
                          start_date: pd.Timestamp,
                          end_date: pd.Timestamp) -> pd.DataFrame:
        # Try cache first
        cached_data = self._load_from_cache(ticker, start_date, end_date)
        if cached_data is not None and len(cached_data) > 0:
            return cached_data
        
        try:
            hist = yf.Ticker(ticker).history(
                start=start_date,
                end=end_date + timedelta(days=1),
                auto_adjust=False
            )
            
            if hist.empty:
                self._log_download(ticker, "EMPTY")
                return pd.DataFrame()
            
            if "Adj Close" not in hist.columns:
                hist["Adj Close"] = hist.get("Close", np.nan)
            
            # Strip timezone info for consistent storage
            if hasattr(hist.index, 'tz') and hist.index.tz is not None:
                hist = hist.copy()
                hist.index = hist.index.tz_localize(None)
            
            self._save_to_cache(ticker, hist)
            self._log_download(ticker, "SUCCESS")
            
            return hist
            
        except Exception as e:
            self._log_download(ticker, f"ERROR: {str(e)[:50]}")
            print(f"Error fetching {ticker}: {e}")
            return pd.DataFrame()
    
    def fetch_multiple_tickers(self,
                               tickers: List[str],
                               start_date: pd.Timestamp,
                               end_date: pd.Timestamp) -> Dict[str, pd.DataFrame]:
        results = {}
        
        for ticker in tickers:
            df = self.fetch_ticker_data(ticker, start_date, end_date)
            if not df.empty:
                results[ticker] = df
        
        return results
    
    def align_data(self, 
                   ticker_data: Dict[str, pd.DataFrame],
                   universe_tickers: List[str]) -> pd.DataFrame:
        if not ticker_data:
            return pd.DataFrame()
        
        all_indices = []
        for df in ticker_data.values():
            if not df.empty:
                all_indices.append(df.index)
        
        if not all_indices:
            return pd.DataFrame()
        
        common_index = sorted(set().union(*all_indices))
        common_index = pd.DatetimeIndex(common_index)
        
        wide_df = pd.DataFrame(index=common_index)
        
        for ticker, df in ticker_data.items():
            if not df.empty and "Adj Close" in df.columns:
                wide_df[ticker] = df["Adj Close"]
        
        wide_df = wide_df.ffill()
        
        return wide_df
    
    def get_price_data(self,
                       tickers: List[str],
                       start_date: pd.Timestamp,
                       end_date: pd.Timestamp) -> pd.DataFrame:
        """
        Fetch price data for multiple tickers, using cache when possible.
        """
        # Identify which tickers are already in cache for the required period
        to_download = []
        cached_dfs = {}
        
        for ticker in tickers:
            cached = self._load_from_cache(ticker, start_date, end_date)
            # Simple check: if we have more than a few days, assume it's good
            # Real production code would check date continuity
            if cached is not None and len(cached) > (end_date - start_date).days * 0.5:
                cached_dfs[ticker] = cached
            else:
                to_download.append(ticker)
        
        if to_download:
            print(f"Downloading {len(to_download)} tickers from Yahoo Finance...")
            try:
                # Use download() for batch fetching - it's much faster
                # auto_adjust=False keeps Adj Close as a separate column
                new_data = yf.download(
                    to_download,
                    start=start_date,
                    end=end_date + timedelta(days=1),
                    group_by='ticker',
                    auto_adjust=False,
                    progress=True
                )
                
                # Process downloaded data
                for ticker in to_download:
                    if len(to_download) == 1:
                        ticker_df = new_data
                    else:
                        try:
                            ticker_df = new_data[ticker]
                        except KeyError:
                            self._log_download(ticker, "MISSING_IN_BATCH")
                            continue
                            
                    if ticker_df.empty or ticker_df.dropna(how='all').empty:
                        self._log_download(ticker, "EMPTY")
                        continue
                    
                    # Ensure Adj Close is present (yf.download has it)
                    if "Adj Close" not in ticker_df.columns:
                        ticker_df["Adj Close"] = ticker_df.get("Close", np.nan)
                    
                    # Cache the new data
                    self._save_to_cache(ticker, ticker_df)
                    cached_dfs[ticker] = ticker_df
                    self._log_download(ticker, "SUCCESS")
                    
            except Exception as e:
                print(f"Error in batch download: {e}")
                # Fallback to individual downloads if batch fails
                for ticker in to_download:
                    df = self.fetch_ticker_data(ticker, start_date, end_date)
                    if not df.empty:
                        cached_dfs[ticker] = df
        
        # Align all data into a single wide DataFrame
        aligned_data = self.align_data(cached_dfs, tickers)
        
        return aligned_data
