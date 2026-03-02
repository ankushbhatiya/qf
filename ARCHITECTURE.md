# QuantFramework: Modular Backtesting Architecture

## 1. Design Philosophy
The QuantFramework is designed for **extensibility**, **reproducibility**, and **survivorship-bias-free** research. It decouples the data source, the universe definition, and the strategy logic, allowing users to "plug and play" new components.

---

## 2. Core Components

### 2.1 Universe Manager (`BaseUniverse`)
Responsible for defining which assets are eligible for trading at any point in time (Point-in-Time).
- **SP500Historical:** Uses GitHub-sourced CSVs to provide a dynamic list of S&P 500 constituents.
- **StaticUniverse:** Provides a fixed list (e.g., "SPY", "QQQ") for benchmarking.

### 2.2 Data Manager (`DataManager`)
A centralized engine for high-performance data acquisition and storage.
- **Source:** Primarily `yfinance` (Adjusted Close).
- **Cache:** Local Parquet storage partitioned by source/ticker.
- **Alignment:** Ensures all tickers in a universe have aligned timestamps before passing to the engine.

### 2.3 Strategy Library (`BaseStrategy`)
Wraps the `bt` (Backtest) library logic into modular classes.
- **Logic:** Each strategy returns a `bt.Strategy` tree.
- **Params:** Strategies define their own required parameters (lookbacks, thresholds) which the UI uses to generate forms dynamically.

### 2.4 Backtest Engine (`Orchestrator`)
The "Glue" that executes the simulation.
1. Receives `Universe`, `Strategy`, and `DateRange`.
2. Fetches/Aligns data via `DataManager`.
3. Runs the `bt.Backtest` with a standardized 0.1% slippage/commission model.
4. Serializes results to the `ResultRegistry`.

### 2.5 Result Registry & Persistence
- **Metadata:** A SQLite database (`results.db`) stores run summaries (ID, Strategy, Params, CAGR, Sharpe).
- **Time-Series:** Parquet files store granular Equity Curves and Trade Logs for every run, keyed by `run_id`.

---

## 3. The UI Layer (Streamlit)

### 3.1 The Runner
- **Discovery:** Scans the `/strategies` and `/universes` folders to populate dropdowns.
- **Config:** Generates input sliders/fields based on the selected strategy's requirements.
- **Execution:** Trigger the Orchestrator and displays real-time progress.

### 3.2 The Comparator
- **Historical Gallery:** A searchable table of all past runs from the SQLite registry.
- **Alignment Engine:** Re-bases multiple selected runs to a starting value of 100 for visual comparison.
- **Tearsheet:** Integrated `QuantStats` report generation for side-by-side risk analysis.

---

## 4. Data Flow
1. **Input:** User selects `MomentumStrategy` + `SP500Historical` + `12m Lookback`.
2. **Retrieve:** Universe Manager identifies ~1,200 unique tickers ever in S&P 500 for the period.
3. **Fetch:** Data Manager downloads/loads `Adj Close` for those 1,200 tickers into a single wide DataFrame.
4. **Mask:** Universe Manager applies a boolean mask to the DataFrame to exclude tickers not in the index on specific dates.
5. **Execute:** `bt` processes the masked DataFrame.
6. **Persist:** Metadata to SQLite; Curves to Parquet.
7. **Display:** UI renders the new result and offers comparison with previous runs.
