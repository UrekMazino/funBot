"""Phase 1 configuration — constants, thresholds, paths.

All decision thresholds here are LOCKED per CONTEXT.md, committed before
any data was collected. They do not move after data exists.
"""

from __future__ import annotations

from pathlib import Path

# ---- paths ----
PROJECT_ROOT = Path(__file__).resolve().parents[2]   # OKXFundingBot/
RESEARCH_DIR = Path(__file__).resolve().parent        # research/funding_arb/
DATA_DIR = RESEARCH_DIR / "data"
FUNDING_DIR = DATA_DIR / "funding_rates"
PERP_DIR = DATA_DIR / "perp_prices"
INDEX_DIR = DATA_DIR / "index_prices"
META_DIR = DATA_DIR / "metadata"
ANALYSIS_DIR = RESEARCH_DIR / "analysis"
EQUITY_DIR = ANALYSIS_DIR / "equity_curves"
LOGS_DIR = RESEARCH_DIR / "logs"

for d in (FUNDING_DIR, PERP_DIR, INDEX_DIR, META_DIR, ANALYSIS_DIR, EQUITY_DIR, LOGS_DIR):
    d.mkdir(parents=True, exist_ok=True)

# ---- API ----
OKX_BASE = "https://www.okx.com"
RATE_LIMIT_SLEEP_S = 0.150          # CONTEXT: stricter of 100ms/150ms
RETRY_429_SLEEP_S = 5.0
RETRY_5XX_SLEEP_S = 2.0

# ---- universe filters (CONTEXT / plan §1.1) ----
TOP_N_CONTRACTS = 25
MIN_24H_VOLUME_USD = 10_000_000     # > $10M / 24h
MIN_HISTORY_DAYS = 180              # >= 6 months listed
COLLECT_DAYS = 365

# ---- data validation (CONTEXT) ----
EXPECTED_FUNDING_ROWS = (1000, 1100)   # ~1095 ±; younger contracts flagged not dropped
MAX_GAP_HOURS = 24
FUNDING_TIMES_UTC = (0, 8, 16)

# ---- cost model defaults (CONTEXT — Step 1.3 starts here) ----
FEES = {
    "perp_taker": 0.0005, "perp_maker": 0.0002,
    "spot_taker": 0.0010, "spot_maker": 0.0008,
}
SLIPPAGE_BY_TIER = {"btc_eth": 0.0001, "top10": 0.0003, "top25": 0.0008}
BASIS_CHANGE_PER_HOLD = {"average": 0.0010, "conservative": 0.0020}

# ---- backtest grid (CONTEXT — Step 1.4, LOCKED) ----
ENTRY_THRESHOLDS_PCT = [0.01, 0.02, 0.03, 0.05, 0.10]
EXIT_THRESHOLDS_PCT = [0.00, 0.005, 0.01, 0.02]
MAX_HOLDING_DAYS = [3, 7, 14, 30]
MAX_CONCURRENT = [1, 3, 5, 10]
POSITION_SIZE_USD = 1000.0

# ---- decision thresholds (CONTEXT — Step 1.5, LOCKED; all must pass for GO) ----
DECISION_GATES = {
    "min_annualized_return_pct": 15.0,
    "max_drawdown_pct": 20.0,
    "min_sharpe": 1.0,
    "min_positive_quarters": 3,          # of 4
    "min_sustained_positive_contracts": 5,
    "stress_max_drawdown_pct": 30.0,
    "param_stability_perturbation": 0.20,
    "capital_range_usd": (1000, 5000),
}
