# Agent Mandates: Working on QuantFramework

This repository is a production-grade quantitative research system. As an AI agent, you must adhere to the following architectural principles, security protocols, and engineering standards to maintain system integrity.

---

## 1. Architectural Philosophy

### 1.1 Decoupled Execution
The system is split into three distinct layers. Never blur the lines between them:
- **Framework:** Pure Python quantitative logic (`bt`, `ffn`, `pandas`). No web dependencies.
- **Backend (API):** FastAPI wrapper around the framework. Handles JSON serialization and data alignment.
- **Frontend (UI):** Next.js + Tailwind + Plotly. Handles visualization and user interaction.

### 1.2 Plugin Architecture
Strategies and Universes are plugins.
- **Adding a Strategy:** Create a class in `framework/strategies/` inheriting from `BaseStrategy`. Register it in `__init__.py`.
- **Adding a Universe:** Create a class in `framework/universes/` inheriting from `BaseUniverse`. Ensure it implements Point-in-Time (PiT) logic to prevent survivorship bias.

---

## 2. Core Engineering Standards

### 2.1 Configuration & Paths (Critical)
- **Absolute Paths:** Always use `framework/config.py` to resolve paths. Never assume the current working directory (`cwd`) is the project root.
- **Single Source of Truth:** All modules (API, Orchestrator, Registry) must import `get_config` from `framework` to ensure they share the same `results.db` and `data/` folder.

### 2.2 Data Integrity (Survivorship Bias)
- **Adjusted Prices:** Only use `Adj Close` for momentum and return calculations. This ensures dividends and splits are accounted for.
- **PiT Compliance:** When fetching a universe for a historical date, you MUST use the `get_tickers(date)` method. Trading today's S&P 500 stocks in 2010 is a fatal error (Survivorship Bias).
- **Cache-First:** Use `DataManager` for all data needs. It implements batch downloading and Parquet caching to prevent IP bans from Yahoo Finance and ensure high-speed research.

### 2.3 Persistence Layer
- **Metadata:** Store run summaries in the SQLite `results.db`.
- **Timeseries:** Store granular equity curves in Parquet format in the `results/` directory, keyed by `run_id`.

---

## 3. Workflow & Verification (The "Shift Left" Mandate)

A task in this repository is **never** considered complete just because the code runs once. You must prove the structural, mathematical, and visual integrity of your changes through rigorous testing.

### 3.1 The "Research -> Strategy -> Execution -> Verification" Cycle
1. **Research:** Map the existing imports and verify package structure. Understand the data flow before touching it.
2. **Strategy:** Propose a plan that respects the plugin architecture. Do not suggest monolithic refactors for isolated features.
3. **Execution:** Apply surgical changes. Use `replace` instead of `write_file` for large existing modules.
4. **Verification (Mandatory):** Execute the appropriate testing layer (see section 3.2). If a test fails, you must diagnose and fix it before reporting success to the user.

### 3.2 The Four Layers of Verification
Depending on the scope of your changes, you must invoke the corresponding tests:

#### A. Backend Core (The Math & Data Layer)
If you modify `framework/core`, `framework/strategies`, or `framework/universes`:
- **Tool:** `pytest`
- **Mandate:** You must write or update tests in `tests/backend/`.
- **Focus:** Assert exact mathematical outputs (e.g., CAGR, Sharpe). Mock external APIs (`yfinance`) using `unittest.mock`. Prove that Point-in-Time (PiT) logic correctly filters historical tickers.

#### B. API Layer (The Contract)
If you modify `api/main.py` or the `Orchestrator`'s return structures:
- **Tool:** `FastAPI TestClient` / `Schemathesis`
- **Mandate:** You must verify that the JSON output strictly adheres to the OpenAPI schema.
- **Focus:** Test edge cases (e.g., empty universes, NaN metrics) to ensure the API returns graceful HTTP error codes (400, 422, 500) rather than crashing the server.

#### C. Frontend UI (The User Experience)
If you modify `frontend/app`, `frontend/src/components`, or `frontend/src/lib`:
- **Tool:** `Vitest`, React Testing Library, `npm run build`
- **Mandate:** You must ensure the TypeScript compiler passes and components render without hydration errors.
- **Focus:** Verify state transitions (Idle -> Loading -> Success/Error) and ensure metrics are formatted correctly (e.g., negative numbers in red).

#### D. End-to-End (The Full System)
If you introduce a major feature (like a new backtest parameter):
- **Tool:** `Playwright`
- **Mandate:** Verify the "Happy Path" from the browser down to the database and back.
- **Focus:** Ensure a user can configure the new parameter in the UI, submit it, the backend computes it, and the results are accurately displayed on the Analytics page.

### 3.3 Agent Self-Correction Protocol
- If a test fails, **read the stack trace carefully**.
- Do not blindly change the test to match broken code.
- Validate whether the *code* broke the business logic or if the *test* is outdated.
- Fix the root cause and re-run the verification step until it passes cleanly.

---

## 4. Security & Safety
- **Credentials:** Never log API keys. Never commit `.env` files.
- **Data Protection:** The `.gitignore` is strict. Never force-add `.parquet` or `.db` files to the repository.
- **Rate Limiting:** Always use batch downloads (`yf.download`) with randomized delays to respect data provider limits.

---

## 5. Troubleshooting Common Pitfalls
- **"No runs found" in UI:** This usually means the API and the Registry are looking at different database paths. Check `Config.project_root`.
- **Plotly SSR Errors:** In Next.js, always use `dynamic(() => import('react-plotly.js'), { ssr: false })` to prevent server-side rendering crashes.
- **Metric NaNs:** Ensure `_compute_metrics` in the Orchestrator handles `NaN` values before saving to SQLite, as SQLite does not support standard floating-point `NaN`.
