import pytest
import pandas as pd
import os
from framework.universes.sp500_historical import SP500Historical

def test_sp500_historical_pit_logic(tmp_path):
    """
    Test Point-in-Time logic for the S&P 500 Historical universe.
    """
    # Create mock CSV
    mock_csv = tmp_path / "sp500_historical.csv"
    
    # S&P 500 changes mock
    # 2010-01-01: AAPL, MSFT
    # 2015-01-01: AAPL, MSFT, TSLA
    csv_content = """date,tickers
2010-01-01,"AAPL,MSFT"
2015-01-01,"AAPL,MSFT,TSLA"
"""
    mock_csv.write_text(csv_content)
    
    # Instantiate universe using our mock directory
    universe = SP500Historical(data_dir=str(tmp_path), refresh=False)
    
    # Test 2010
    tickers_2010 = universe.get_tickers(pd.Timestamp("2010-01-01"))
    assert tickers_2010 == ["AAPL", "MSFT"]
    
    # Test 2014 (should still be 2010 composition)
    tickers_2014 = universe.get_tickers(pd.Timestamp("2014-12-31"))
    assert tickers_2014 == ["AAPL", "MSFT"]
    
    # Test 2015
    tickers_2015 = universe.get_tickers(pd.Timestamp("2015-01-01"))
    assert tickers_2015 == ["AAPL", "MSFT", "TSLA"]
