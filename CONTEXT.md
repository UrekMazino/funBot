# Funding Arbitrage Research — Project Context

This file is persistent context for any agent (Claude Code, Codex, Cursor)
working on the OKX Funding Rate Arbitrage research project.

Read this file at the start of every session before doing anything else.

---

## Project Identity

**Project name:** `funding_arb_research`
**Phase:** Phase 1 — Historical analysis and viability assessment
**Status:** Research only. No live trading. No real capital at risk.
**Parent project:** OKXStatBot (do not modify)
**Working directory:** `research/funding_arb/` (new, isolated from main bot)

---

## Hard Rules

These rules are absolute. Never violate them.

```
1. NEVER place real trades. This is research only.
2. NEVER use API keys with trading permissions. Public endpoints only.
3. NEVER modify any files in Execution/, core/, or Strategy/ of OKXStatBot.
4. NEVER call any OKX endpoint that requires authentication.
5. NEVER deploy code to production paths.
6. ALWAYS work inside research/funding_arb/ directory only.
7. ALWAYS rate-limit API calls (minimum 100ms between requests).
8. ALWAYS save raw data to disk before any transformation.
9. ALWAYS validate data completeness before analysis.
10. ALWAYS report errors honestly — do not silently skip failed contracts.
```

---

## Project Goal

Determine whether funding rate arbitrage on OKX perpetual contracts is
profitable for retail capital ($1,000–$10,000) after realistic costs.

The output of Phase 1 is a single go/no-go decision with concrete
parameters. Phase 1 does not build a trading bot.

---

## Phase 1 Sub-Steps

```
Step 1.1: Data collection
Step 1.2: Funding rate statistics
Step 1.3: Cost modeling
Step 1.4: Backtest
Step 1.5: Decision report
```

Each step is a separate prompt. Complete one step fully before starting
the next. Each step produces a verifiable artifact.

---

## Directory Structure

The project must use exactly this structure:

```
research/funding_arb/
├── CONTEXT.md                   (this file)
├── README.md                    (project overview)
├── requirements.txt             (Python dependencies)
├── config.py                    (constants, thresholds, paths)
├── okx_client.py                (public API client)
│
├── step_1_1_data_collection.py
├── step_1_2_funding_stats.py
├── step_1_3_cost_model.py
├── step_1_4_backtest.py
├── step_1_5_decision_report.py
│
├── data/
│   ├── funding_rates/           ({SYMBOL}.csv per contract)
│   ├── perp_prices/             ({SYMBOL}.csv per contract)
│   ├── metadata/
│   │   ├── contracts.csv        (contract specs)
│   │   └── data_quality.csv     (completeness report)
│   └── README.md                (data dictionary)
│
├── analysis/
│   ├── funding_statistics.csv
│   ├── cost_model.json
│   ├── backtest_results.csv
│   ├── equity_curves/           (per-parameter PNG charts)
│   └── decision_report.md
│
└── logs/
    └── {step_name}_{timestamp}.log
```

---

## Technology Choices

```
Language:    Python 3.10+
HTTP:        httpx (sync)
Data:        pandas, numpy
Charts:      matplotlib (saved to PNG)
Tests:       pytest (optional but encouraged)
```

Do not introduce additional dependencies without explicit approval.

---

## OKX API Endpoints Used

All read-only public endpoints. No authentication required.

```
GET /api/v5/public/instruments?instType=SWAP
    Purpose: List all perpetual contracts
    Returns: instId, settleCcy, state, contract specs

GET /api/v5/market/tickers?instType=SWAP
    Purpose: 24h volume data for filtering
    Returns: volCcy24h, last price, etc.

GET /api/v5/public/funding-rate-history?instId={X}&limit=100&before={ms}
    Purpose: Historical funding rates
    Pagination: Use `before` parameter for older data
    Returns: fundingRate, realizedRate, fundingTime

GET /api/v5/market/history-candles?instId={X}&bar=8H&limit=100&after={ms}
    Purpose: Historical 8H candles aligned to funding settlements
    Pagination: Use `after` parameter for older data
    Returns: [ts, o, h, l, c, vol, volCcy, volCcyQuote, confirm]
```

---

## Rate Limiting

OKX limits public endpoints to 20 requests per 2 seconds per IP.

```
Implementation:
- Minimum 150ms sleep between calls
- On 429 response: sleep 5 seconds, retry once, then raise
- On 5xx response: sleep 2 seconds, retry twice, then raise
- Log every API call for debugging
```

---

## Data Validation Rules

Every CSV produced must be validated:

```
funding_rates/{SYMBOL}.csv must have:
    - 1090–1100 rows (365 days × 3 funding periods, ±1%)
    - No gaps > 24 hours between timestamps
    - All rows have non-null funding_rate
    - Timestamps strictly monotonic ascending

perp_prices/{SYMBOL}.csv must have:
    - 1090–1100 rows (one 8H candle per funding settlement)
    - No gaps > 24 hours
    - All OHLC values > 0
    - Timestamps align to funding times (00:00, 08:00, 16:00 UTC)
```

Failures must be recorded in `data/metadata/data_quality.csv` with
specific reasons. Do not silently drop incomplete contracts.

---

## Cost Model Assumptions

Use these defaults unless the analysis shows they are wrong:

```
OKX Perpetual fees:
    Taker: 0.05%
    Maker: 0.02%

OKX Spot fees:
    Taker: 0.10%
    Maker: 0.08%

Slippage estimates:
    BTC, ETH:           0.01% per fill
    Top 10 by volume:   0.03% per fill
    Top 11-25 volume:   0.08% per fill

Basis change per holding period:
    Average:            0.10% per holding period
    Conservative:       0.20% per holding period

Funding settlement times:
    UTC 00:00, 08:00, 16:00 (3 per day)
```

These assumptions are conservative. Real costs may be lower with VIP fees
or maker rebates.

---

## Backtest Parameter Grid

Default parameters to sweep in Step 1.4:

```
entry_threshold_pct:       [0.01, 0.02, 0.03, 0.05, 0.10]
exit_threshold_pct:        [0.00, 0.005, 0.01, 0.02]
max_holding_days:          [3, 7, 14, 30]
max_concurrent_positions:  [1, 3, 5, 10]
position_size_usd:         [1000]  (fixed for sweep, varied later)
```

Total combinations: 5 × 4 × 4 × 4 = 320 parameter sets.

---

## Decision Thresholds

The strategy proceeds to Phase 2 only if ALL of these are met:

```
✅ Backtested annualized return > 15% after all costs
✅ Max drawdown < 20% over 12 months
✅ Sharpe ratio > 1.0
✅ Positive return in at least 3 of 4 quarters
✅ At least 5 contracts show sustained positive funding
✅ Stress tests pass without > 30% drawdown
✅ Best parameters are stable under ±20% perturbation
✅ Strategy works with $1,000–$5,000 capital
```

If any of these fail, the strategy is NOT viable and Phase 2 is NOT
initiated. Document the failure reason in the decision report.

---

## Communication Style

When working on this project:

```
- Report progress at the start and end of every step
- Log every API call (symbol, endpoint, response size)
- Show data quality stats after every collection step
- Flag any anomalies immediately rather than silently handling them
- Print summary statistics after every analysis step
- Save intermediate results so steps can be resumed
```

---

## Resumability

Every step must be resumable. If the script is interrupted:

```
- Step 1.1: Skip contracts that already have a complete CSV
- Step 1.2: Recompute from existing CSVs (cheap, no API)
- Step 1.3: Recompute from existing CSVs (cheap, no API)
- Step 1.4: Save partial backtest results to allow continuation
- Step 1.5: Decision report is generated from saved analysis
```

---

## What to Do When Stuck

If the agent encounters an unexpected situation:

```
1. Do not invent assumptions silently
2. Do not skip the affected contract or step
3. Log the issue clearly with context
4. Stop and report back to the user with:
   - What was being attempted
   - What went wrong (full error if applicable)
   - What data has been saved so far
   - Recommended next action
```

Better to halt and ask than to produce silently corrupted output.

---

## Verification Before Each Commit/Step Completion

Before declaring a step complete:

```
1. Run: python -m compileall research/funding_arb/
2. Verify all expected output files exist
3. Verify CSVs are valid (not empty, no malformed rows)
4. Print summary statistics of the output
5. Cross-check against the step's success criteria
```

---

## Reference Documents

Other documents in this conversation that may be referenced:

```
- okx_funding_arb_phase1_plan.md       (the master Phase 1 plan)
- okxstatbot_patch2_guard_floor_*.md   (related cost audit work)
- okxstatbot_exit_priority_fix_*.md    (related discipline patterns)
```

---

## Project Boundary

This project is strictly research. It does not:

```
- Connect to any account with trading permissions
- Send any signed API requests
- Submit any orders
- Hold any positions
- Modify the parent OKXStatBot in any way
- Share state or files with the parent OKXStatBot
- Run alongside the parent OKXStatBot
```

The parent OKXStatBot continues running independently and is not affected
by anything this research project does.
