# Phase 1 Amendment — 92-Day Re-Scope + Forward Accumulation
## Operator-ratified 2026-06-11. Gates re-locked BEFORE Step 1.2 runs.

**Trigger:** Step 1.1 hit a verified hard API wall — OKX's public funding-rate-history retains only ~92 days (probed two ways; commit `3bb03c1`). The plan's 12-month premise is unachievable from the specified source. Operator chose: **re-scope to the 92 days that exist + accumulate forward until 12 months.**

**Legitimacy:** one re-scope, justified by an instrument wall that predates any results (the D1-re-spec precedent in the parent program). The gates below are re-locked NOW, before any funding statistic, cost model, or backtest result exists. They do not move after data is analyzed.

---

## Re-locked decision gates (92-day window)

| # | Original gate (12-month) | Re-scoped gate (92-day) |
|---|---|---|
| 1 | Annualized return > 15% after costs | Same threshold, annualized from the 92-day window — carries EXTRAPOLATION caveat |
| 2 | Max drawdown < 20% over 12 months | Max drawdown < 20% over the window (noted: weaker test — less time to draw down) |
| 3 | Sharpe > 1.0 | Same (noisier estimate at 92d; borderline resolves DOWN) |
| 4 | Positive in ≥ 3 of 4 quarters | **Positive in ≥ 2 of 3 months** |
| 5 | ≥ 5 contracts sustained positive funding | Same (computable at 92d) |
| 6 | Stress tests < 30% drawdown | Limited to scenarios the window CONTAINS (worst 30-day sub-window, high-vol days, flip storms). Scenarios absent from the window (e.g., bear regime if none occurred) = **NOT-EVALUABLE, listed explicitly** — never assumed passed |
| 7 | Parameter stability ± 20% | Same |
| 8 | Works at $1,000–$5,000 | Same |

## Verdict semantics (re-locked)

> **NO-GO at 92 days is DECISIVE.** A strategy that cannot pass on a single quarter would not be saved by the year. Phase 2 does not happen; the data and analysis are preserved; the accumulator may still run for future reference.
>
> **GO at 92 days is PRELIMINARY ONLY — it does NOT authorize the Phase 2 bot build.** It routes to: continue forward accumulation; **re-run all gates at ~6 months of accumulated data, and again at ~12 months**; the original 12-month gates (including 3-of-4 quarters) apply at the 12-month re-run. Build authorization requires the gates to hold on the accumulated window, not the extrapolated one.
>
> **Lock direction:** the project wants GO — borderline resolves DOWN; NOT-EVALUABLE stress scenarios are named, never waived; annualization from one quarter is a caveat on every number it touches.

## Forward accumulation (the operator's "gradually accumulate until a year")

- Tool: `accumulate_funding.py` — idempotent top-up of all funding/perp/index CSVs from the public API; dedupes by timestamp; appends only new settlements.
- **Cadence requirement: run at least monthly** (the API retains ~92 days rolling; monthly leaves ~2 months of slack before anything is lost). More often is harmless.
- Milestones: ~6 months of data ≈ September 2026 (gate re-run #1); ~12 months ≈ March 2027 (gate re-run #2, original gates).
- The single regime caveat stands until the window spans regimes: the current 92 days are one market regime; every conclusion is conditional on it until accumulation diversifies the sample.

---

*Amendment v1.0, 2026-06-11, operator-ratified ("Go for option A... gradually we accumulate until we reach a year"). Committed before Step 1.2 output exists. One re-scope; a second wall does not get a second re-scope without operator ratification.*
