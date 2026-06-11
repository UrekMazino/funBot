# Phase 1 Decision Report — OKX Funding-Rate Arbitrage
## Verdict: **NO-GO** — decisive per AMENDMENT_92D_RESCOPE (2026-06-12)

*Gates locked at commit a90dbb3 (before any data); re-locked for the 92-day window at*
*97d2cc5 (before any statistic). Per the amendment: **NO-GO at 92 days is DECISIVE** —*
*a strategy that cannot pass on a single quarter would not be saved by the year.*
*Phase 2 (bot build) is NOT initiated.*

## 1. Executive summary

- **Strategy viable: NO.** Of the 320 locked parameter combinations, **0 are net-positive**;
  192 never execute a single trade; the best combination makes 1 trade in 92 days and loses $0.76.
- **Root cause 1 — the opportunity is structurally untradeable:** the only contracts with
  material funding (BEAT 68% ann / 97% positive; LAB -176%; H -128%; XAU 7%) have **no spot
  market** on OKX. The strategy (short perp + long spot) cannot exist on them. This is not
  a regime accident: perp-first listings are precisely where funding runs hot.
- **Root cause 2 — the tradeable universe is micro-positive:** the 21 spot-available contracts
  annualize at 1.6–4.6% mean funding, while retail taker costs (0.30–0.42% round trip) need
  **5.1% annualized funding at even a 30-day hold** (10.9% at 14d, 21.9% at 7d) to break even.
  The arithmetic fails before the backtest even runs; the backtest confirms it with real prices.
- **Root cause 3 — threshold entries never fire:** at the lowest locked entry threshold
  (0.01%/period), capture on tradeable contracts is 0–1.4% of periods. The strategy as
  designed is idle ~99% of the time and pays a round trip whenever it isn't.

## 2. Funding behavior (92-day window, 25 contracts)

| Group | Annualized mean funding | Note |
|---|---|---|
| BEAT (no spot) | +68.3% | 97% positive, 52% capture above 0.01% — the one real opportunity, untradeable |
| H / LAB (no spot) | -128% / -176% | rich for the REVERSE trade — but that's long-perp + short-spot; shorting spot is not retail-feasible, and the perp-perp variant is the pairs-differential structure the parent program already closed (spread risk >> carry) |
| Majors (BTC/ETH/SOL/...) | +1.6% to +4.6% | 60–76% positive periods, but micro-rates (median ~0.005%/8h) |
| Regime split | +0.0042%/period (BTC up) vs -0.0045% (down) | funding is regime-dependent; single-regime caveat applies |

## 3. Cost analysis

- Round trip (open+close, both legs): **0.30% all-taker / 0.20% all-maker** + 4xslippage by tier.
- Break-even annualized funding: **153% @1d hold, 51% @3d, 21.9% @7d, 10.9% @14d, 5.1% @30d.**
- The best tradeable contract (NEAR, 4.55% ann) sits **below break-even at every holding period**
  in the locked grid. Maker fees (0.20% RT) lower the 30d bar to ~3.4% — still above all but
  two tradeable contracts' means, before basis risk and funding flips (19–40 flips/month).

## 4. Backtest results (320 locked combos, real settlement prices, taker+slippage costs)

- Combos executing >=1 trade: **128/320**. Net-positive: **0/320**.
- Best combo: entry>0.02% exit<0.005% hold<=7d k=1 -> 1 trade(s), net $-0.76, ann -0.15%, Sharpe -0.16.
- Equity curve of the best combo: `analysis/equity_curves/best_combo.png` (flat, one losing trade).

## 5. Gate table (re-locked, AMENDMENT_92D_RESCOPE)

| Gate | Evidence | Result |
|---|---|---|
| 1. Annualized return > 15% after costs | best combo -0.15% (net $-0.76); 0/320 combos net-positive | **FAIL** |
| 2. Max drawdown < 20% | passes trivially (near-zero exposure) — MOOT without returns | **MOOT** |
| 3. Sharpe > 1.0 | best combo Sharpe -0.16 | **FAIL** |
| 4. Positive in >= 2 of 3 months (re-scoped) | best combo months positive: 0/1 | **FAIL** |
| 5. >= 5 contracts sustained positive funding | 19 contracts > 60% positive periods — but micro-positive (tradeable-universe means 1.6-4.6% annualized) | **PASS (hollow)** |
| 6. Stress tests < 30% drawdown | NOT-EVALUABLE / MOOT — no profitable base case exists to stress | **MOOT** |
| 7. Parameter stability +/-20% | MOOT — no positive parameter region exists to be stable around | **FAIL** |
| 8. Works at $1,000-$5,000 | MOOT — no configuration is profitable at any capital | **FAIL** |

> ALL gates must pass for GO. Result: **NO-GO.**

## 6. Honest limitations & caveats

- **Single regime:** the 92 days span one market regime (mixed up/down by the 30d-MA split).
  The failure margin, however, is 5–10x: a quarter with 2–3x richer funding on tradeable
  contracts still fails the break-even arithmetic. Regime change is monitored for free via the
  accumulator (below), not assumed away.
- **4h-interval alignment:** ~50% of HMSTR/ALLO/TON/ZEC/HYPE settlements (those at 04/12/20 UTC)
  lack matching price rows and were skipped (recorded, not silent). At their capture rates and
  rate sizes (~0.01–0.02%/period vs $3–4 round-trip cost), including them cannot flip any combo's
  sign — each entry needs ~7–13 days above threshold to break even; their rates collapse within
  a few periods (19–40 flips/month).
- **Annualization from one quarter** is an extrapolation; carried on every number above.
- The backtest charges taker fees; a maker-execution variant lowers costs ~30% and changes
  nothing (entries still never fire; tradeable funding still below even the maker break-even).

## 7. What continues (per the amendment) and what would reopen this

- **The accumulator keeps running (monthly)** — free. Gate re-runs at ~6 months (Sep 2026)
  and ~12 months (Mar 2027) are already scheduled by the amendment. If the funding regime
  changes materially, those re-runs will see it. That is the honest channel for revisiting —
  scheduled re-measurement, not hope.
- **Reopen conditions (any one):** OKX lists spot markets for high-funding perps (breaks root
  cause 1); sustained funding regime >=3x current on spot-available contracts (breaks root
  cause 2); maker/VIP fee tier + execution infra cutting round trip below ~0.10% (moves the
  break-even floor under the observed funding). Each is checkable in minutes from the
  accumulated data.
- **Phase 2 (bot build): NOT initiated.** Per the plan's own words: "If Phase 1 shows the
  strategy is not viable after costs, you stop here and avoid building a bot that loses money."

---

*Generated by step_1_5_decision_report.py from saved artifacts (funding_statistics.csv,*
*cost_model.json, backtest_results.csv). Total Phase 1 cost: $0 live, ~1,200 public API calls,*
*one session. The plan worked exactly as written.*