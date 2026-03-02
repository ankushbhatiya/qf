# QuantFramework - Momentum-Based Backtesting System

A modular, extensible backtesting framework for quantitative trading strategies with survivorship-bias-free S&P 500 historical data.

## Features

- **Modular Architecture**: Decoupled universe, strategy, and engine components
- **Survivorship-Bias-Free**: Uses historical S&P 500 constituents with point-in-time membership
- **Data Persistence**: Automatic caching of price data in Parquet format
- **Result Tracking**: SQLite registry for backtest metadata and metrics
- **Modern Next.js UI**: Production-ready web interface with interactive charts

## Prerequisites

- Python 3.9 or higher
- Node.js 18+ and npm
- pip (Python package manager)

## How to Start

### Step 1: Setup Backend API

```bash
cd gemini-bt
pip install -r requirements.txt
uvicorn api.main:app --reload
```

The API will be available at `http://localhost:8000` with Swagger UI at `/docs`.

### Step 2: Setup Frontend

```bash
cd frontend
npm install
npm run dev
```

The Next.js app will be available at `http://localhost:3000`.

### Step 3: Run Your First Backtest

1. Open your browser to `http://localhost:3000`
2. Navigate to the **Runner** page (`/runner`)
3. Configure and run a backtest:
   - Select "StaticUniverse" or "SP500Historical"
   - Choose "MomentumStrategy"
   - Set date range
   - Click "Run Backtest"

---

## Development Environment Setup

### Backend (FastAPI) Development

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install fastapi uvicorn python-multipart pytest httpx
pytest tests/api/
uvicorn api.main:app --reload
```

### Frontend (Next.js) Development

```bash
cd frontend
npm install
npm run dev
npm run build
npx tsc --noEmit
```

### Environment Variables

Create `.env.local` in `frontend/`:
```
NEXT_PUBLIC_API_URL=http://localhost:8000
```

---

## Project Structure

```
gemini-bt/
├── api/                   # FastAPI Backend
│   ├── main.py           # FastAPI application with CORS
│   └── __init__.py
├── frontend/              # Next.js Frontend
│   ├── app/              # App Router pages
│   │   ├── runner/       # Backtest runner page
│   │   ├── comparator/   # Run comparison page
│   │   └── analytics/[id]/  # Detailed analytics page
│   ├── components/       # React components
│   │   ├── HealthCheck.tsx
│   │   └── QueryClientProvider.tsx
│   └── src/
│       └── lib/api/      # API client and hooks
│           ├── client.ts  # Typed API client
│           └── hooks.ts   # React Query hooks
├── framework/
│   ├── core/             # Core components
│   │   ├── orchestrator.py    # Main backtest engine
│   │   ├── data_manager.py    # Data acquisition/caching
│   │   ├── registry.py        # SQLite persistence
│   │   └── strategy_factory.py # Dynamic strategy loading
│   ├── universes/        # Universe implementations
│   │   ├── base.py, sp500_historical.py, static.py
│   └── strategies/       # Strategy implementations
│       ├── base.py, momentum.py
├── tests/api/            # API tests
│   └── test_endpoints.py # pytest tests for FastAPI
├── data/                 # Cached price data (Parquet files)
├── results/              # Backtest results (SQLite + Parquet)
├── requirements.txt      # Python dependencies
└── NEXTJS_MIGRATION_PLAN.md  # Migration plan and status
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | API information |
| GET | `/api/strategies` | List available strategies with parameters |
| GET | `/api/universes` | List available universes |
| POST | `/api/backtest` | Run a backtest (query params) |
| GET | `/api/runs` | List all backtest runs |
| GET | `/api/runs/{id}` | Get specific run details |
| GET | `/api/runs/{id}/timeseries` | Get time series equity data |

---

## Strategies

### MomentumStrategy
- **Description**: Relative momentum strategy ranking assets by return over a lookback period
- **Parameters**:
  - `lookback_period` (default: 12): Months of historical data to calculate momentum
  - `lag_period` (default: 1): Periods to lag momentum signal
  - `n_long` (default: 5): Number of long positions

### SimpleMovingAverageStrategy
- **Description**: Basic SMA crossover strategy for benchmarking
- **Parameters**:
  - `fast_ma` (default: 50): Fast moving average period
  - `slow_ma` (default: 200): Slow moving average period

---

## Testing Architecture

The project employs a multi-layered testing architecture to ensure reliability across all components.

### 1. Backend Core & API Tests (Python / Pytest)
Tests the mathematical correctness of quantitative strategies, data fetching logic, and the FastAPI endpoints.

```bash
# Run from project root
pytest tests/backend/ tests/api/ -v
```

### 2. Frontend Component Tests (Vitest + React Testing Library)
Validates React components, UI logic, and hooks.

```bash
cd frontend
npm run test
```

### 3. End-to-End System Tests (Playwright)
Validates the complete user journey from browser interaction to backend data retrieval.

```bash
cd frontend
npx playwright test
```

Expected output for backend tests:
```
======================== X passed, Y warnings in Zs ========================
```

---

## Migration Status: Streamlit → Next.js

| Phase | Status |
|-------|--------|
| FastAPI Backend Setup | ✅ Complete |
| API Testing (13 tests) | ✅ Passing |
| Next.js Project Init | ✅ Complete |
| API Client & React Query | ✅ Complete |
| shadcn/ui + Plotly.js | ✅ Integrated |
| Runner Page (`/runner`) | ✅ Complete |
| Comparator Page (`/comparator`) | ✅ Complete |
| Analytics Deep Dive (`/analytics/[id]`) | ✅ Complete |

See `NEXTJS_MIGRATION_PLAN.md` for detailed implementation notes.

---

## Requirements

### Python Dependencies
- **Python**: 3.9+
- **pandas** >= 2.0.0
- **numpy** >= 1.24.0
- **yfinance** >= 0.2.36
- **bt** (backtesting.py) >= 0.2.10
- **fastapi** >= 0.109.0 (API server)
- **uvicorn** >= 0.27.0 (ASGI server)

### Frontend Dependencies (npm)
- **React** 18+
- **Next.js** 16+ with TypeScript
- **Tailwind CSS** v4
- **Plotly.js** for charts

---

## Troubleshooting

**Issue**: yfinance data download fails
- **Solution**: Check internet connectivity. Data is cached on first run.

**Issue**: Module not found errors in Python
- **Solution**: Ensure dependencies installed with `pip install -r requirements.txt`

**Issue**: Next.js path resolution errors
- **Solution**: Verify `tsconfig.json` has `"@/*": ["./src/*"]`

**Issue**: CORS errors when frontend can't reach backend
- **Solution**: Ensure FastAPI is running and `NEXT_PUBLIC_API_URL` points to correct address

## License

MIT License - See LICENSE file for details.
