import pytest
import pandas as pd
from unittest.mock import patch, MagicMock
from framework.core.data_manager import DataManager

@patch("yfinance.Ticker")
@patch("yfinance.download")
def test_data_manager_caching_and_fetching(mock_download, mock_ticker, tmp_path):
    """
    Test that DataManager calls yfinance properly and caches results.
    """
    # Setup mock dataframe to return
    dates = pd.date_range("2020-01-01", "2020-01-05")
    mock_df = pd.DataFrame({
        "Open": [100]*5, "High": [105]*5, "Low": [95]*5,
        "Close": [102]*5, "Adj Close": [102]*5, "Volume": [1000]*5
    }, index=dates)
    
    # Configure mock download (batch)
    mock_download.return_value = mock_df
    
    # Configure mock ticker (individual fallback)
    mock_ticker_instance = MagicMock()
    mock_ticker_instance.history.return_value = mock_df
    mock_ticker.return_value = mock_ticker_instance
    
    # Create DataManager with a temporary directory
    manager = DataManager(cache_dir=str(tmp_path))
    
    start_date = pd.Timestamp("2020-01-01")
    end_date = pd.Timestamp("2020-01-05")
    
    # First call: should trigger download
    res1 = manager.get_price_data(["AAPL"], start_date, end_date)
    assert "AAPL" in res1.columns
    assert len(res1) == 5
    
    # Verify yfinance.download was called
    mock_download.assert_called_once()
    
    # Verify file is saved in cache
    cache_file = tmp_path / "AAPL.parquet"
    assert cache_file.exists()
    
    # Reset mock to ensure it's not called again
    mock_download.reset_mock()
    
    # Second call: should read from cache
    res2 = manager.get_price_data(["AAPL"], start_date, end_date)
    assert "AAPL" in res2.columns
    assert len(res2) == 5
    
    # yfinance.download should NOT be called
    mock_download.assert_not_called()
