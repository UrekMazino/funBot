# OKX Funding Rate Arbitrage Bot — Phase 1 Plan

## Historical Funding Rate Analysis & Strategy Viability Assessment

---

## Purpose

Before writing a single line of bot code, determine whether funding rate
arbitrage is genuinely profitable for your situation using historical
OKX data.

Phase 1 produces three deliverables:

1. A statistical assessment of funding rate behavior across OKX perpetuals
2. A backtest of the basic strategy with realistic costs
3. A go/no-go decision with concrete parameters for Phase 2 (the bot build)

If Phase 1 shows the strategy is not viable after costs, you stop here
and avoid building a bot that loses money. If it is viable, Phase 1
produces the exact thresholds and contract list you need for Phase 2.

---

## What Phase 1 Is NOT

- Not a bot build
- Not paper trading
- Not live capital deployment
- Not strategy tuning beyond basic parameter discovery

Phase 1 is read-only research using historical data. No real money is
involved. No live API trades. No bot code beyond data collection scripts.

---

## Prerequisites

### Tools You Need

```
Python 3.10+
OKX API credentials (read-only key is sufficient)
pandas, numpy, matplotlib (or plotly)
requests or httpx
A folder to store historical data CSVs
```

### Knowledge You Need

```
Understanding of:
- Perpetual swap contracts
- Funding rate mechanics
- Delta-neutral positioning
- Basis (perp price vs spot price)
- Trading fees (maker vs taker)
```

You already have all of this from building OKXStatBot.

### Time Investment

```
Phase 1.1 — Data collection:      4-6 hours
Phase 1.2 — Funding rate analysis: 3-4 hours
Phase 1.3 — Cost modeling:         2-3 hours
Phase 1.4 — Backtest:              4-6 hours
Phase 1.5 — Decision report:       2-3 hours
Total:                             15-22 hours
```

This can be spread across a week of part-time work.

---

## Phase 1.1 — Historical Data Collection

### Goal

Build a local dataset of historical funding rates and prices for all
liquid OKX perpetual contracts over the last 12 months.

### Data Sources

OKX REST API endpoints:

```
GET /api/v5/public/funding-rate-history?instId={symbol}
    Returns: historical funding rates with timestamps

GET /api/v5/market/history-candles?instId={symbol}&bar=8H
    Returns: 8-hour candles aligned to funding settlement times
    
GET /api/v5/public/instruments?instType=SWAP
    Returns: list of all perpetual contracts and their specs
    
GET /api/v5/market/index-candles?instId={index}&bar=8H
    Returns: 8-hour candles for the underlying index price
    (used as spot proxy for basis calculation)
```

### Contract Universe

Start with the top 30 perpetuals by 24-hour volume:

```
For each contract:
- Symbol (e.g. BTC-USDT-SWAP)
- 24h volume in USD
- Contract multiplier
- Min/max size constraints
- Maker fee
- Taker fee
- Funding settlement times (00:00, 08:00, 16:00 UTC for OKX)
```

Filter to:

```
- Volume > $10M per 24h (ensures you can enter/exit)
- USDT-margined contracts (simpler accounting)
- At least 6 months of trading history (avoid new listings)
```

This typically yields 15-25 contracts after filtering.

### Data to Collect Per Contract

For each contract, collect 365 days of:

```
Funding rate history:
- timestamp
- funding_rate (signed percentage)
- realized_rate (what actually settled)

Price history (8H candles aligned to funding):
- timestamp
- perp_open, perp_high, perp_low, perp_close
- volume

Index/spot proxy:
- timestamp
- index_open, index_high, index_low, index_close
```

### Storage Format

Save to local CSVs with consistent schema:

```
data/
├── funding_rates/
│   ├── BTC-USDT-SWAP.csv
│   ├── ETH-USDT-SWAP.csv
│   └── ...
├── perp_prices/
│   ├── BTC-USDT-SWAP.csv
│   └── ...
├── index_prices/
│   ├── BTC-USD-INDEX.csv
│   └── ...
└── metadata/
    └── contracts.csv  (specs for all contracts)
```

### Collection Script Structure

The script should:

```
1. Fetch the contract list once
2. For each contract:
   a. Paginate funding rate history (max 100 records per call)
   b. Paginate price candles (max 100 candles per call)
   c. Save to CSV
   d. Rate-limit: sleep 100ms between calls to avoid bans
3. Validate completeness:
   - Check that funding history has ~1095 entries (3 per day × 365 days)
   - Flag any gaps > 24 hours
   - Report any contracts with incomplete data
```

### Output of Phase 1.1

```
✅ Local dataset of 12 months of funding rates for 15-25 contracts
✅ Aligned price data for basis calculation
✅ Contract specs (fees, sizes) for cost modeling
✅ Data quality report flagging any gaps or anomalies
```

---

## Phase 1.2 — Funding Rate Analysis

### Goal

Understand the statistical properties of funding rates so you can set
realistic entry/exit thresholds.

### Required Statistics Per Contract

```
funding_rate_stats = {
    "mean_funding_rate_pct":         average across full year
    "median_funding_rate_pct":       median (robust to outliers)
    "std_funding_rate_pct":          standard deviation
    "min_funding_rate_pct":          most negative value seen
    "max_funding_rate_pct":          most positive value seen
    "pct_periods_positive":          % of 8h periods with positive rate
    "pct_periods_negative":          % of 8h periods with negative rate
    "pct_periods_above_0.01":        % above 0.01% per 8h
    "pct_periods_above_0.03":        % above 0.03% per 8h
    "pct_periods_above_0.05":        % above 0.05% per 8h
    "pct_periods_above_0.10":        % above 0.10% per 8h
    "annualized_mean_pct":           mean × 3 × 365
    "consecutive_positive_periods":  max streak of positive rates
    "consecutive_negative_periods":  max streak of negative rates
    "funding_volatility_pct":        std / abs(mean)
}
```

### Annualized Return Distribution

For each contract, compute the **distribution** of annualized funding
rates, not just the average:

```
For threshold T in [0.01, 0.02, 0.03, 0.05, 0.10]:
    periods_above_T = count of 8h periods with funding > T%
    capture_rate = periods_above_T / total_periods
    
    avg_funding_when_above_T = mean of funding rates when above T
    annualized_if_only_capturing_above_T = avg × 3 × 365 × capture_rate
```

This tells you: "If I only enter when funding is above X%, what annualized
return do I capture, and how often is the bot actually in a position?"

### Funding Rate Behavior Questions to Answer

1. **Which contracts have the highest sustained positive funding?**
   ```
   Rank contracts by mean_funding_rate over 12 months
   Filter to those with > 60% positive periods
   ```

2. **Which contracts have the most stable funding (low flip risk)?**
   ```
   Compute consecutive_positive_periods
   Higher number = more stable, less risk of mid-trade flip
   ```

3. **Is high funding rate correlated with high volatility?**
   ```
   For each contract, correlate funding_rate with realized_volatility
   If correlation is strong, high funding may come with high basis risk
   ```

4. **How often do funding rates flip from positive to negative?**
   ```
   Count sign changes per month per contract
   More flips = more entry/exit friction = more fees paid
   ```

5. **Are funding rates higher during specific market regimes?**
   ```
   Compute average funding during:
   - BTC uptrend periods (3-month moving average rising)
   - BTC downtrend periods (3-month moving average falling)
   - BTC sideways periods (range-bound)
   ```

### Output of Phase 1.2

```
✅ Per-contract funding rate statistics table
✅ Annualized return potential at various thresholds
✅ Ranked list of best contracts for the strategy
✅ Regime analysis showing when strategy works best
✅ Funding flip frequency for risk assessment
```

---

## Phase 1.3 — Cost Modeling

### Goal

Build a realistic cost model so the backtest reflects true profitability,
not theoretical returns.

### Components of True Cost

**1. Trading Fees**

```
OKX perpetual fees (as of latest):
- Taker: 0.05% per fill
- Maker: 0.02% per fill (or rebate if VIP)

OKX spot fees:
- Taker: 0.10%
- Maker: 0.08%

Per round-trip (open + close on both legs):
- All taker: 4 × 0.05-0.10% = ~0.30% round trip
- All maker: 4 × 0.02-0.08% = ~0.12% round trip
- Mixed: typical retail ~0.20% round trip
```

**2. Slippage**

```
Slippage depends on:
- Order size relative to orderbook depth
- Pair liquidity
- Market volatility at fill time

For Phase 1, estimate conservatively:
- BTC, ETH: 0.01% slippage per fill (very liquid)
- Top 10 perps: 0.03% per fill
- Top 11-25 perps: 0.05-0.10% per fill
- Lower volume: 0.10-0.30% per fill
```

**3. Basis Risk Cost**

```
The perp price ≠ spot price exactly. The difference (basis) can widen
or narrow during the trade.

If you enter when basis is wide and exit when basis has narrowed:
    basis_cost = (entry_basis - exit_basis) × notional
    
For modeling:
    Average basis change per holding period = ~0.05-0.20%
    This is a real, often-overlooked cost
```

**4. Funding Settlement Timing**

```
Funding is paid every 8 hours at:
- 00:00 UTC
- 08:00 UTC  
- 16:00 UTC

To collect funding, you must hold the position THROUGH the settlement.
If you enter at 07:55 and exit at 08:05, you collect 1 funding payment.
If you enter at 08:05, you wait 8 hours for the next.

Backtest must account for which funding periods are actually captured.
```

**5. Spot Position Costs**

If using actual spot (not perp + perp):

```
- Spot doesn't have funding rate
- Spot may charge custody / borrow if shorted
- For long spot, no ongoing cost beyond entry/exit fees
```

### Total Cost Per Trade Formula

```
total_cost_pct = (entry_fee + exit_fee) × 2 legs
                + (entry_slippage + exit_slippage) × 2 legs
                + expected_basis_change
                + execution_friction_buffer

For typical retail at $1000 notional:
total_cost_pct ≈ 0.15-0.30% round trip
total_cost_usd ≈ $1.50-$3.00 per trade

Break-even funding rate:
break_even_pct = total_cost_pct
break_even_annualized = total_cost_pct × 3 × 365 / holding_period_days

If you hold for 1 day: break_even ≈ 55% annualized (huge)
If you hold for 7 days: break_even ≈ 8% annualized (manageable)
If you hold for 14 days: break_even ≈ 4% annualized (easy)
```

This calculation is the most important output of Phase 1.3 — it tells you
the minimum holding period for the strategy to be profitable.

### Output of Phase 1.3

```
✅ Cost model with realistic fee and slippage assumptions
✅ Break-even funding rate at various holding periods
✅ Sensitivity analysis: how returns change as costs vary
✅ Minimum viable holding period
```

---

## Phase 1.4 — Backtest

### Goal

Simulate the strategy over the past 12 months using the historical data
and cost model. Determine realistic returns and identify failure modes.

### Strategy Rules to Backtest

Start with the simplest possible version:

```
ENTRY RULE:
    Check funding rate of all eligible contracts every 8 hours
    If funding_rate > entry_threshold_pct:
        Open short perp + long spot in equal $ amount
        Position size: fixed_position_size_usd

EXIT RULE:
    If funding_rate < exit_threshold_pct:
        Close both legs
    If basis > max_basis_pct:
        Close both legs (basis blowout protection)
    If position_age > max_holding_days:
        Close both legs (forced rotation)

POSITION SIZING:
    Equal $ allocation across active positions
    Max concurrent positions: 5
    Capital per position: total_capital / max_positions
```

### Parameter Sweep

Test a grid of parameters to find optimal settings:

```
entry_threshold_pct values:    [0.01, 0.02, 0.03, 0.05, 0.10]
exit_threshold_pct values:     [0.00, 0.005, 0.01, 0.02]
max_holding_days values:       [3, 7, 14, 30]
max_concurrent_positions:      [1, 3, 5, 10]
```

For each combination, compute:

```
backtest_results = {
    "total_return_pct":           total return over 12 months
    "annualized_return_pct":      annualized
    "max_drawdown_pct":           worst peak-to-trough decline
    "sharpe_ratio":               return / volatility
    "win_rate":                   % of profitable closed positions
    "avg_trade_pnl_usd":          average trade outcome
    "avg_holding_days":           average position duration
    "trades_executed":            total number of trades
    "total_fees_paid_usd":        cumulative fees
    "total_funding_collected":    cumulative funding income
    "total_basis_pnl":            cumulative basis cost
    "trades_lost_to_basis":       trades where basis cost > funding income
    "trades_lost_to_flip":        trades exited at loss due to funding flip
}
```

### Realistic Backtest Considerations

**1. No look-ahead bias**

```
At each timestep T, only use data available before T:
- Funding rate at T is known (it's the historical record)
- But the decision must be made on data from T-1 settlement
- Don't peek at the next funding rate when deciding to hold
```

**2. Realistic execution**

```
Assume:
- Orders fill at the next candle's open price (not the close)
- Fees are charged on every fill
- Slippage is added to fills (positive on buys, negative on sells)
- Partial fills are not modeled (assume full fill at moderate size)
```

**3. Capital constraints**

```
Model with actual capital amounts:
- Test at $500, $1000, $5000, $10000
- Account for minimum order sizes per contract
- Some contracts have $100+ minimum trade size
- Smaller capital may not be able to access all contracts
```

**4. Survivorship bias**

```
Use the contract list as it existed at each point in time
Some contracts launched mid-year, some were delisted
The backtest should reflect what was actually tradeable each day
```

### Stress Test Scenarios

Beyond the base backtest, run these specific scenarios:

```
1. Worst month: Compute return in the worst 30-day window
2. Bear market period: Backtest only on declining BTC periods
3. Low funding period: Backtest months where funding < 0.01% average
4. High volatility period: Backtest during BTC moves > 20% in a week
5. Funding flip storm: Backtest periods with many sign changes
```

If the strategy survives these stress tests with positive expectancy,
it's robust. If any single scenario produces catastrophic losses,
add risk management rules and re-test.

### Output of Phase 1.4

```
✅ Backtest results table for all parameter combinations
✅ Best-performing parameter set with annualized return and Sharpe
✅ Worst-case drawdown scenarios
✅ Failure mode analysis (when does the strategy lose money?)
✅ Capital efficiency curve (returns at different capital levels)
✅ Equity curve chart showing month-by-month performance
```

---

## Phase 1.5 — Decision Report

### Goal

Synthesize the analysis into a clear go/no-go decision with specific
parameters for Phase 2.

### Decision Framework

The strategy is viable if all of these are true:

```
✅ Backtested annualized return > 15% after all costs
✅ Max drawdown < 20% over the 12-month period
✅ Sharpe ratio > 1.0
✅ Strategy works across multiple market regimes (not just bull)
✅ Best parameters are stable (small changes don't break results)
✅ Capital efficiency: works at $1000-$5000 capital level
✅ At least 5 contracts show sustained positive funding
✅ Stress test scenarios survive without catastrophic loss
```

The strategy is NOT viable if any of these are true:

```
❌ Backtested return < 10% after costs
❌ Returns only positive in bull market periods
❌ Max drawdown > 30%
❌ Best parameters are very narrow (overfitting risk)
❌ Requires > $20k capital to be profitable
❌ Most return comes from 1-2 outlier months
❌ Strategy depends on a single contract performing well
```

### Required Decision Document

The Phase 1 final report must contain:

```
Section 1: Executive Summary (1 page)
- Strategy viable: YES / NO / CONDITIONAL
- Expected annualized return after costs
- Required minimum capital
- Estimated time to break even
- Main risks identified

Section 2: Funding Rate Behavior (2-3 pages)
- Per-contract funding rate statistics
- Best contracts ranked by sustainability
- Market regime analysis
- Funding flip frequency

Section 3: Cost Analysis (1-2 pages)
- Realistic fee and slippage assumptions
- Break-even thresholds by holding period
- Cost sensitivity analysis

Section 4: Backtest Results (3-5 pages)
- Parameter sweep results
- Optimal parameters identified
- Equity curve
- Drawdown chart
- Trade-by-trade analysis
- Stress test results

Section 5: Implementation Recommendations (1-2 pages)
- Specific contracts to trade
- Specific entry/exit thresholds
- Position sizing rules
- Risk management requirements
- Phase 2 (bot build) priorities

Section 6: Honest Limitations (1 page)
- What the backtest cannot predict
- How real-world execution will differ
- What could break the strategy in production
```

### Decision Outcomes

**Outcome A: Strategy is clearly profitable**

```
Annualized return > 20% after costs
Max drawdown < 15%
Stable across regimes
→ Proceed to Phase 2 (bot build)
→ Use identified parameters as starting point
→ Plan for paper trading before live capital
```

**Outcome B: Strategy is conditionally profitable**

```
Annualized return 10-20% after costs
Some regime dependency
Acceptable drawdown
→ Build but be cautious
→ Start with smaller capital
→ Add stricter risk controls
→ Plan for extended paper trading
```

**Outcome C: Strategy is not viable**

```
Annualized return < 10% after costs
OR catastrophic drawdowns
OR works only in narrow conditions
→ Stop here
→ Consider alternative strategies
→ Save the data and analysis for future reference
```

---

## What This Phase 1 Does NOT Address

These are deferred to later phases:

```
- Bot architecture and code design (Phase 2)
- Paper trading validation (Phase 3)
- Live deployment (Phase 4)
- Position monitoring UI (Phase 5)
- Cross-exchange variant (Phase 6)
- Automated capital scaling (Phase 7)
```

Phase 1 is purely about: "Should I even build this?"

---

## Phase 1 Completion Checklist

```
✅ Data collected for top 15-25 OKX perpetuals over 12 months
✅ Data quality validated, gaps documented
✅ Funding rate statistics computed per contract
✅ Annualized return potential analyzed at multiple thresholds
✅ Cost model built with realistic fee/slippage assumptions
✅ Break-even analysis completed
✅ Backtest run across parameter grid
✅ Stress test scenarios completed
✅ Equity curve and drawdown charts produced
✅ Best-performing parameter set identified
✅ Failure modes documented
✅ Decision report written
✅ Go/no-go decision made
✅ If GO: Phase 2 parameters defined
✅ If NO-GO: Reasons documented for future reference
```

---

## Codex Prompt for Phase 1.1 (Data Collection)

Use this prompt to start the data collection step:

```
You are starting Phase 1 of building a funding rate arbitrage bot
for OKX. This is research only — no trading code, no live execution.

Goal:
Collect 12 months of historical funding rates and prices for the top
25 OKX perpetual contracts by volume.

Create a new module:

research/funding_arb/
├── data_collection.py
├── config.py
└── data/
    ├── funding_rates/
    ├── perp_prices/
    └── metadata/

data_collection.py must:

1. Fetch contract list from /api/v5/public/instruments?instType=SWAP
   Filter to:
   - USDT-margined contracts
   - 24h volume > $10M
   - At least 6 months of history

2. For each contract, fetch:
   - Funding rate history (paginated, 100 per call, last 365 days)
   - 8H price candles aligned to funding settlement times
   - Save to CSV in data/ subdirectories

3. Rate limit: 100ms sleep between API calls

4. Validate after collection:
   - Each contract should have ~1095 funding entries
   - Flag any gaps > 24 hours
   - Report contracts with incomplete data

5. Output a data_quality_report.csv showing per-contract:
   - rows_collected
   - earliest_timestamp
   - latest_timestamp
   - gaps_detected
   - is_complete (True/False)

Use OKX public API endpoints. No API key required for these endpoints.

Do not modify any OKXStatBot files.
Do not deploy any trading code.
This is pure data collection only.

Run:
python -m research.funding_arb.data_collection
```

---

## Expected Cost of Phase 1

```
Capital required:  $0 (no live trades)
Time required:     15-22 hours over 1-2 weeks
Risk:              None (read-only data collection and analysis)
Output:            Clear yes/no decision on Phase 2
```

If the answer is no, you've saved yourself weeks of building a bot
that wouldn't work. If the answer is yes, you have validated thresholds
and contract selections that make Phase 2 much faster to build.

---

## Phase 1 vs Phase 2 Boundary

```
Phase 1 (this plan):
- Data collection
- Statistical analysis
- Backtest with realistic costs
- Decision report

Phase 2 (later, only if Phase 1 says GO):
- Bot architecture design
- Live API integration
- Position management
- Risk controls
- Reconciliation
- Logging and monitoring
- Paper trading framework
```

Do not skip Phase 1. Backtest discipline is the difference between
trading a strategy and gambling on a hypothesis.
