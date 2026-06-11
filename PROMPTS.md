# Funding Arbitrage Phase 1 — Step-By-Step Prompts

Use these prompts in order with Claude Code, Codex, Cursor, or any
agentic coding environment.

**Before starting:** Place `CONTEXT.md` in the project root and reference
it at the start of every prompt.

---

## How to Use These Prompts

```
1. Open your agentic coding tool (Claude Code, Cursor, etc.)
2. Make sure CONTEXT.md is accessible to the agent
3. Paste Prompt 0 to set up the project structure
4. Verify the output before moving to Prompt 1
5. Repeat for each prompt in order
6. Do not skip ahead — each step depends on the previous
```

Each prompt has three parts:
- **Setup** — what the agent should read first
- **Task** — what to build or run
- **Verification** — how to confirm it worked

---

## Prompt 0 — Project Initialization

```
Read CONTEXT.md at the project root before doing anything else.

This is the first step of the funding arbitrage research project.
You are setting up the project structure only. Do not write data
collection logic yet — that comes in Step 1.1.

Tasks:

1. Create the exact directory structure specified in CONTEXT.md under
   research/funding_arb/

2. Create requirements.txt with:
   httpx>=0.27.0
   pandas>=2.0.0
   numpy>=1.24.0
   matplotlib>=3.7.0
   pytest>=7.4.0

3. Create config.py with constants:
   - OKX_BASE_URL = "https://www.okx.com"
   - DATA_DIR (Path to data/)
   - All directory paths
   - MIN_VOLUME_24H_USD = 10_000_000
   - DAYS_HISTORY = 365
   - RATE_LIMIT_SLEEP_MS = 150
   - MAX_CONTRACTS = 25
   - FUNDING_HISTORY_LIMIT = 100
   - CANDLES_LIMIT = 100

4. Create okx_client.py with a minimal public API client:
   - Class OKXPublicClient with httpx.Client
   - Method _get(path, params) handling rate limits and 429/5xx retries
   - Method get_instruments()
   - Method get_24h_tickers()
   - Method get_funding_rate_history(inst_id, before_ms, limit)
   - Method get_history_candles(inst_id, bar, after_ms, limit)
   - Method close()
   - Log every API call with symbol, endpoint, and response size

5. Create README.md briefly describing the project.

6. Verify by running:
   python -m compileall research/funding_arb/

Do not execute any actual data collection.
Do not call any OKX endpoints during setup.
Stop after the structure is created and compileall passes.

Report back with:
- Confirmation that all directories exist
- Output of `tree research/funding_arb/`
- Confirmation that compileall passed
- Any deviations from CONTEXT.md and why
```

---

## Prompt 1 — Step 1.1: Data Collection

```
Read CONTEXT.md before starting.

This is Step 1.1 — historical data collection. You are pulling 12 months
of funding rates and 8H price candles for the top OKX perpetual contracts.

Tasks:

1. Create step_1_1_data_collection.py with these stages:

   STAGE A — Contract filtering:
   - Call client.get_instruments() once
   - Call client.get_24h_tickers() once
   - Filter to:
     * settleCcy == "USDT"
     * state == "live"
     * 24h USD volume > MIN_VOLUME_24H_USD (use volCcy24h × last price)
   - Sort by volume descending
   - Take top MAX_CONTRACTS
   - Save to data/metadata/contracts.csv with columns:
     instId, settleCcy, state, ctVal, ctMult, tickSz, lotSz,
     minSz, lever, vol_usd_24h, last_price

   STAGE B — Funding rate collection:
   For each contract in contracts.csv:
   - Fetch funding rate history paginated backwards from now
   - Continue until reaching ts < (now - 365 days)
   - Save to data/funding_rates/{instId}.csv with columns:
     ts, datetime_utc, funding_rate, realized_rate, funding_time
   - Sleep RATE_LIMIT_SLEEP_MS between API calls
   - Resume support: if CSV already has > 1080 rows, skip

   STAGE C — Price candle collection:
   For each contract:
   - Fetch 8H candles paginated backwards from now
   - Continue until reaching ts < (now - 365 days)
   - Save to data/perp_prices/{instId}.csv with columns:
     ts, datetime_utc, open, high, low, close, volume, volume_quote
   - Sleep RATE_LIMIT_SLEEP_MS between API calls
   - Resume support: skip if CSV already has > 1080 rows

   STAGE D — Data quality validation:
   For each contract, validate:
   - Funding CSV has 1090–1100 rows
   - Price CSV has 1090–1100 rows
   - No gaps > 24 hours
   - All values are valid (non-null, positive prices)
   Save data/metadata/data_quality.csv with columns:
     instId, funding_rows, price_rows, earliest_ts, latest_ts,
     funding_gaps, price_gaps, is_complete, issues

2. Run the script. Expect 30–90 minutes of execution time.

3. Report back with:
   - List of contracts selected (and why others were filtered out)
   - Per-contract row counts
   - Any contracts marked is_complete=False with reasons
   - Total API calls made
   - Total wall-clock runtime

Do not skip stages.
Do not silently drop contracts with issues — log them.
Do not modify any OKXStatBot files.
```

---

## Prompt 2 — Step 1.2: Funding Rate Statistics

```
Read CONTEXT.md before starting.

This is Step 1.2 — statistical analysis of funding rates. No API calls.
All data is already on disk from Step 1.1.

Tasks:

1. Create step_1_2_funding_stats.py.

2. For each contract in data/metadata/contracts.csv with is_complete=True:

   Load data/funding_rates/{instId}.csv and compute:

   Basic statistics:
   - mean_funding_rate_pct
   - median_funding_rate_pct
   - std_funding_rate_pct
   - min_funding_rate_pct
   - max_funding_rate_pct
   - annualized_mean_pct = mean × 3 × 365

   Distribution metrics:
   - pct_periods_positive
   - pct_periods_negative
   - pct_periods_above_0_005   (above 0.005%)
   - pct_periods_above_0_01    (above 0.01%)
   - pct_periods_above_0_03    (above 0.03%)
   - pct_periods_above_0_05    (above 0.05%)
   - pct_periods_above_0_10    (above 0.10%)

   Stability metrics:
   - max_consecutive_positive  (longest run of positive periods)
   - max_consecutive_negative  (longest run of negative periods)
   - sign_changes_per_month    (average flips per 30-day window)
   - funding_volatility        (std / abs(mean))

   Threshold capture analysis:
   For each threshold T in [0.01, 0.02, 0.03, 0.05]:
   - periods_above_T
   - capture_rate = periods_above_T / total_periods
   - avg_funding_when_above_T
   - annualized_if_capturing_only_above_T

3. Save to analysis/funding_statistics.csv with one row per contract.

4. Generate three rankings:
   - Top 10 by mean funding rate (analysis/ranking_by_mean.csv)
   - Top 10 by consecutive positive streak (analysis/ranking_by_stability.csv)
   - Top 10 by annualized capture above 0.03% threshold
     (analysis/ranking_by_capture.csv)

5. Generate one chart per ranking saved to analysis/charts/:
   - chart_mean_funding.png      (bar chart)
   - chart_stability.png         (bar chart of max consecutive positive)
   - chart_capture_rates.png     (line chart per threshold)

6. Report back with:
   - Top 10 contracts by annualized funding capture above 0.03%
   - Any contracts where mean funding is negative (skip these in Step 1.4)
   - Average sign_changes_per_month across all contracts
   - Are there any clear regime patterns (e.g. always-positive contracts)?

Do not write trading logic in this step.
Do not call any APIs.
This step should complete in under 5 minutes.
```

---

## Prompt 3 — Step 1.3: Cost Model

```
Read CONTEXT.md before starting.

This is Step 1.3 — building the cost model. No API calls.

Tasks:

1. Create step_1_3_cost_model.py.

2. Build a Python module that exports:

   estimate_trade_cost(
       contract_inst_id: str,
       position_size_usd: float,
       use_maker_for_entry: bool = False,
       use_maker_for_exit: bool = False,
       holding_days: float = 7.0,
       slippage_tier: str = "auto",  # "btc_eth", "top10", "top25", or "auto"
   ) -> dict

   Returns:
   {
       "entry_fees_usd": float,
       "exit_fees_usd": float,
       "entry_slippage_usd": float,
       "exit_slippage_usd": float,
       "basis_cost_usd": float,
       "total_cost_usd": float,
       "total_cost_pct": float,
       "break_even_funding_rate_pct": float,
       "break_even_annualized_pct": float,
   }

3. Use the cost assumptions from CONTEXT.md:
   - Perp fees: 0.05% taker, 0.02% maker
   - Spot fees: 0.10% taker, 0.08% maker
   - Slippage tiers:
     * BTC, ETH:    0.01% per fill
     * Top 10:      0.03% per fill
     * Top 11-25:   0.08% per fill
   - Basis change: 0.10% per holding period

4. The slippage_tier="auto" should:
   - Look up the contract's rank in data/metadata/contracts.csv by volume
   - Assign BTC/ETH explicitly
   - Top 10 by volume = top10 tier
   - 11-25 = top25 tier

5. Generate analysis/cost_model.json containing:
   - cost_assumptions (all rate values used)
   - per_contract_costs at position_size_usd = 1000:
     * For each contract: total_cost_pct, break_even_annualized_pct
   - sensitivity_table:
     * Position sizes: [500, 1000, 2500, 5000, 10000]
     * For BTC and ETH: cost_pct at each size
     * For top10 average: cost_pct at each size

6. Generate analysis/charts/cost_sensitivity.png:
   - X-axis: holding days (1, 3, 7, 14, 30)
   - Y-axis: break-even annualized funding rate
   - One line per slippage tier
   This shows the user how long they need to hold to be profitable.

7. Report back with:
   - Break-even funding rates at 1-day, 7-day, 14-day, 30-day holds
   - The minimum viable holding period (where break-even < 0.03%)
   - Any contracts with cost > 0.5% round trip (flag as marginal)

Do not assume costs lower than the CONTEXT.md defaults without explicit
justification.
```

---

## Prompt 4 — Step 1.4: Backtest

```
Read CONTEXT.md before starting.

This is Step 1.4 — backtesting the strategy across a parameter grid.

This is the most important step. It determines whether the strategy is
viable. Take time and be careful.

Tasks:

1. Create step_1_4_backtest.py.

2. Build a backtest engine with these rules:

   FOR each parameter combination from the grid in CONTEXT.md:
       FOR each 8-hour funding period across 365 days:
           STEP A — Check existing positions:
               For each open position:
                   - Receive the funding payment for this period
                   - Update unrealized PnL based on basis change
                   - If position_age >= max_holding_days: exit
                   - If current_funding < exit_threshold_pct: exit
                   - If abs(basis) > max_basis_pct: exit (default 1%)

           STEP B — Open new positions:
               For each eligible contract (not already in position):
                   - Get current funding rate
                   - If funding_rate > entry_threshold_pct:
                       AND active_positions < max_concurrent_positions:
                       AND available_capital >= position_size_usd:
                       - Open: short perp + long spot equivalent
                       - Charge entry fees and slippage
                       - Record entry_funding_rate, entry_basis, entry_ts

           STEP C — Record state:
               - Total equity
               - Active position count
               - Cumulative funding income
               - Cumulative fees paid
               - Cumulative basis PnL

3. Realistic execution rules:
   - Orders fill at the NEXT period's open price (no look-ahead)
   - Fees from cost model are applied on every fill
   - Slippage from cost model is applied on every fill
   - Basis cost is the difference between entry basis and exit basis
   - Funding payment = position_size × funding_rate at settlement

4. Run the full parameter grid (320 combinations).

5. For each combination, save to analysis/backtest_results.csv:
   - param_set_id, entry_threshold_pct, exit_threshold_pct,
     max_holding_days, max_concurrent_positions, position_size_usd
   - total_return_pct
   - annualized_return_pct
   - max_drawdown_pct
   - sharpe_ratio (use risk-free rate = 0)
   - win_rate (% of profitable closed positions)
   - avg_trade_pnl_usd
   - avg_holding_days
   - trades_executed
   - total_fees_paid_usd
   - total_funding_collected_usd
   - total_basis_pnl_usd
   - trades_lost_to_flip (exit_funding < entry_funding by > 50%)
   - trades_lost_to_basis (basis_cost > funding_income for that trade)

6. Identify the best parameter set:
   - Filter to combinations meeting all decision thresholds in CONTEXT.md
   - Among those, rank by Sharpe ratio
   - Save the top 5 to analysis/best_parameters.csv

7. Generate equity curve charts for the top 5:
   - analysis/equity_curves/top_{N}_{param_id}.png
   - Show: equity over time, drawdown periods shaded, trade markers

8. Run stress tests on the best parameter set:
   - Worst 30-day window return
   - Bear market period (find a 60-day window where BTC declined)
   - Low funding period (find a month where avg funding < 0.01%)
   - High volatility period
   Save results to analysis/stress_tests.csv

9. Report back with:
   - Best parameter set details
   - Top 5 by Sharpe with key metrics
   - Number of combinations meeting all decision thresholds
   - Number that failed each threshold
   - Stress test results
   - Any unexpected patterns or anomalies

Expected runtime: 30-60 minutes for the full grid.
Save partial results every 10 parameter sets so the run is resumable.

Do not optimize until you see real results.
Do not curve-fit by adding parameters not in the grid.
```

---

## Prompt 5 — Step 1.5: Decision Report

```
Read CONTEXT.md before starting.

This is Step 1.5 — synthesizing all analysis into a go/no-go decision.

Tasks:

1. Create step_1_5_decision_report.py.

2. Load all analysis artifacts:
   - data/metadata/contracts.csv
   - data/metadata/data_quality.csv
   - analysis/funding_statistics.csv
   - analysis/cost_model.json
   - analysis/backtest_results.csv
   - analysis/best_parameters.csv
   - analysis/stress_tests.csv

3. Apply the decision thresholds from CONTEXT.md:
   - ALL thresholds met → DECISION: PROCEED to Phase 2
   - 1 threshold failed → DECISION: CONDITIONAL (build with caveats)
   - 2+ thresholds failed → DECISION: HALT (do not build)

4. Generate analysis/decision_report.md with these sections:

   Section 1: Executive Summary (1 page)
   - Decision: PROCEED / CONDITIONAL / HALT
   - Expected annualized return after costs
   - Required minimum capital
   - Estimated time to first profitable month
   - Top 3 risks identified

   Section 2: Funding Rate Behavior (2-3 pages)
   - Per-contract funding statistics summary
   - Best 5 contracts ranked
   - Regime analysis (when does strategy work?)
   - Funding flip frequency

   Section 3: Cost Analysis (1-2 pages)
   - Cost assumptions used
   - Break-even thresholds table
   - Cost sensitivity to position size

   Section 4: Backtest Results (3-5 pages)
   - Best parameter set with full metrics
   - Top 5 parameter sets table
   - Equity curve description
   - Drawdown periods analysis
   - Trade-level summary
   - Stress test outcomes

   Section 5: Implementation Recommendations (1-2 pages)
   IF PROCEED:
   - Specific contracts to trade
   - Specific entry threshold
   - Specific exit threshold
   - Specific max holding period
   - Specific max concurrent positions
   - Specific minimum capital
   - Phase 2 bot build priorities

   IF CONDITIONAL:
   - Which threshold failed and by how much
   - What additional risk controls are needed
   - Whether further analysis could resolve the conditional status

   IF HALT:
   - Which thresholds failed
   - Whether the failure is fundamental or fixable
   - Whether alternative strategies are suggested

   Section 6: Honest Limitations (1 page)
   - What the backtest cannot predict
   - Live execution differences from backtest
   - What could break the strategy in production
   - Confidence level in the decision (high / medium / low)

5. The report must be in plain markdown, not exceed 15 pages when
   rendered, and contain no unsupported claims.

6. Report back with:
   - The decision (PROCEED / CONDITIONAL / HALT)
   - The single most important finding
   - The single biggest risk
   - Whether you have sufficient confidence in the decision

If confidence is LOW, recommend extending the analysis (more contracts,
longer history, additional stress tests) before committing to Phase 2.
```

---

## Prompt 6 — Final Review (Optional but Recommended)

```
Read CONTEXT.md and analysis/decision_report.md.

This is a final integrity check before either:
- Stopping (if decision is HALT)
- Proceeding to Phase 2 (if decision is PROCEED or CONDITIONAL)

Tasks:

1. Review the decision report for:
   - Any unsupported claims
   - Any contradictions between sections
   - Any decision thresholds applied incorrectly
   - Any missing analysis that should be added

2. Re-verify the decision by re-running the threshold checks from
   CONTEXT.md against analysis/backtest_results.csv and confirming
   the decision matches.

3. Check that all expected artifacts exist:
   - All CSVs from each step
   - All charts referenced in the report
   - Logs from each step's run

4. Run final verification:
   python -m compileall research/funding_arb/
   ls -la research/funding_arb/analysis/
   ls -la research/funding_arb/data/

5. Report back with:
   - Confirmation that the decision is sound
   - Any issues found in the report
   - List of artifacts produced
   - If PROCEED: a one-paragraph summary of Phase 2 inputs
   - If HALT: a one-paragraph summary of why and what to try next

Do not modify the decision report unless you find a clear error.
If you disagree with the decision, explain why with evidence.
```

---

## Total Time Estimate

```
Prompt 0: 10 minutes
Prompt 1: 30-90 minutes (mostly API rate-limited)
Prompt 2: 5-10 minutes
Prompt 3: 10-15 minutes
Prompt 4: 30-60 minutes
Prompt 5: 15-20 minutes
Prompt 6: 10 minutes

Total agent time: 2-4 hours
Total elapsed time: half a day (with breaks between prompts)
```

---

## What This Workflow Gives You

```
✅ Clear decision framework with objective thresholds
✅ Reproducible analysis from raw data
✅ Resumable steps if anything fails
✅ No risk to live trading or capital
✅ Concrete parameters for Phase 2 (if decision is PROCEED)
✅ Clear stop signal if strategy is not viable
```

The agent does the implementation. The CONTEXT.md keeps it disciplined.
You review the output between steps and have the final decision.
