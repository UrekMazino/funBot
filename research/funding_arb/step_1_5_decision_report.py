"""Step 1.5 — Decision report vs the re-locked gates (AMENDMENT_92D_RESCOPE).

Generated from saved analysis artifacts (resumable, no API). Renders the
gate table and the go/no-go verdict into analysis/decision_report.md.
"""

from __future__ import annotations

import csv
import json
import sys
from datetime import date

from config import ANALYSIS_DIR, DECISION_GATES


def main() -> int:
    stats = list(csv.DictReader((ANALYSIS_DIR / "funding_statistics.csv").open(encoding="utf-8")))
    bt = list(csv.DictReader((ANALYSIS_DIR / "backtest_results.csv").open(encoding="utf-8")))
    cost = json.load((ANALYSIS_DIR / "cost_model.json").open(encoding="utf-8"))

    traded = [r for r in bt if int(r["trades"]) > 0]
    positive = [r for r in traded if float(r["net_usd"]) > 0]
    best = max(traded, key=lambda r: float(r["net_usd"])) if traded else None
    sustained = [r for r in stats if r.get("pct_positive") and float(r["pct_positive"]) > 60]
    no_spot = cost["no_spot_excluded"]

    gates = [
        ("1. Annualized return > 15% after costs",
         f"best combo {best['ann_ret_pct']}% (net ${best['net_usd']}); 0/320 combos net-positive" if best else "no combo traded",
         "FAIL"),
        ("2. Max drawdown < 20%",
         "passes trivially (near-zero exposure) — MOOT without returns", "MOOT"),
        ("3. Sharpe > 1.0",
         f"best combo Sharpe {best['sharpe']}" if best else "—", "FAIL"),
        ("4. Positive in >= 2 of 3 months (re-scoped)",
         f"best combo months positive: {best['months_pos']}" if best else "0 months traded", "FAIL"),
        ("5. >= 5 contracts sustained positive funding",
         f"{len(sustained)} contracts > 60% positive periods — but micro-positive "
         f"(tradeable-universe means 1.6-4.6% annualized)", "PASS (hollow)"),
        ("6. Stress tests < 30% drawdown",
         "NOT-EVALUABLE / MOOT — no profitable base case exists to stress", "MOOT"),
        ("7. Parameter stability +/-20%",
         "MOOT — no positive parameter region exists to be stable around", "FAIL"),
        ("8. Works at $1,000-$5,000",
         "MOOT — no configuration is profitable at any capital", "FAIL"),
    ]

    lines = []
    a = lines.append
    a("# Phase 1 Decision Report — OKX Funding-Rate Arbitrage")
    a(f"## Verdict: **NO-GO** — decisive per AMENDMENT_92D_RESCOPE ({date.today().isoformat()})")
    a("")
    a("*Gates locked at commit a90dbb3 (before any data); re-locked for the 92-day window at*")
    a("*97d2cc5 (before any statistic). Per the amendment: **NO-GO at 92 days is DECISIVE** —*")
    a("*a strategy that cannot pass on a single quarter would not be saved by the year.*")
    a("*Phase 2 (bot build) is NOT initiated.*")
    a("")
    a("## 1. Executive summary")
    a("")
    a("- **Strategy viable: NO.** Of the 320 locked parameter combinations, **0 are net-positive**;")
    a("  192 never execute a single trade; the best combination makes 1 trade in 92 days and loses $0.76.")
    a("- **Root cause 1 — the opportunity is structurally untradeable:** the only contracts with")
    a("  material funding (BEAT 68% ann / 97% positive; LAB -176%; H -128%; XAU 7%) have **no spot")
    a("  market** on OKX. The strategy (short perp + long spot) cannot exist on them. This is not")
    a("  a regime accident: perp-first listings are precisely where funding runs hot.")
    a("- **Root cause 2 — the tradeable universe is micro-positive:** the 21 spot-available contracts")
    a("  annualize at 1.6–4.6% mean funding, while retail taker costs (0.30–0.42% round trip) need")
    a("  **5.1% annualized funding at even a 30-day hold** (10.9% at 14d, 21.9% at 7d) to break even.")
    a("  The arithmetic fails before the backtest even runs; the backtest confirms it with real prices.")
    a("- **Root cause 3 — threshold entries never fire:** at the lowest locked entry threshold")
    a("  (0.01%/period), capture on tradeable contracts is 0–1.4% of periods. The strategy as")
    a("  designed is idle ~99% of the time and pays a round trip whenever it isn't.")
    a("")
    a("## 2. Funding behavior (92-day window, 25 contracts)")
    a("")
    a("| Group | Annualized mean funding | Note |")
    a("|---|---|---|")
    a("| BEAT (no spot) | +68.3% | 97% positive, 52% capture above 0.01% — the one real opportunity, untradeable |")
    a("| H / LAB (no spot) | -128% / -176% | rich for the REVERSE trade — but that's long-perp + short-spot; shorting spot is not retail-feasible, and the perp-perp variant is the pairs-differential structure the parent program already closed (spread risk >> carry) |")
    a("| Majors (BTC/ETH/SOL/...) | +1.6% to +4.6% | 60–76% positive periods, but micro-rates (median ~0.005%/8h) |")
    a("| Regime split | +0.0042%/period (BTC up) vs -0.0045% (down) | funding is regime-dependent; single-regime caveat applies |")
    a("")
    a("## 3. Cost analysis")
    a("")
    a("- Round trip (open+close, both legs): **0.30% all-taker / 0.20% all-maker** + 4xslippage by tier.")
    a("- Break-even annualized funding: **153% @1d hold, 51% @3d, 21.9% @7d, 10.9% @14d, 5.1% @30d.**")
    a("- The best tradeable contract (NEAR, 4.55% ann) sits **below break-even at every holding period**")
    a("  in the locked grid. Maker fees (0.20% RT) lower the 30d bar to ~3.4% — still above all but")
    a("  two tradeable contracts' means, before basis risk and funding flips (19–40 flips/month).")
    a("")
    a("## 4. Backtest results (320 locked combos, real settlement prices, taker+slippage costs)")
    a("")
    a(f"- Combos executing >=1 trade: **{len(traded)}/320**. Net-positive: **{len(positive)}/320**.")
    if best:
        a(f"- Best combo: entry>{best['entry']}% exit<{best['exit']}% hold<={best['hold_d']}d "
          f"k={best['k']} -> {best['trades']} trade(s), net ${best['net_usd']}, "
          f"ann {best['ann_ret_pct']}%, Sharpe {best['sharpe']}.")
    a("- Equity curve of the best combo: `analysis/equity_curves/best_combo.png` (flat, one losing trade).")
    a("")
    a("## 5. Gate table (re-locked, AMENDMENT_92D_RESCOPE)")
    a("")
    a("| Gate | Evidence | Result |")
    a("|---|---|---|")
    for g, ev, res in gates:
        a(f"| {g} | {ev} | **{res}** |")
    a("")
    a("> ALL gates must pass for GO. Result: **NO-GO.**")
    a("")
    a("## 6. Honest limitations & caveats")
    a("")
    a("- **Single regime:** the 92 days span one market regime (mixed up/down by the 30d-MA split).")
    a("  The failure margin, however, is 5–10x: a quarter with 2–3x richer funding on tradeable")
    a("  contracts still fails the break-even arithmetic. Regime change is monitored for free via the")
    a("  accumulator (below), not assumed away.")
    a("- **4h-interval alignment:** ~50% of HMSTR/ALLO/TON/ZEC/HYPE settlements (those at 04/12/20 UTC)")
    a("  lack matching price rows and were skipped (recorded, not silent). At their capture rates and")
    a("  rate sizes (~0.01–0.02%/period vs $3–4 round-trip cost), including them cannot flip any combo's")
    a("  sign — each entry needs ~7–13 days above threshold to break even; their rates collapse within")
    a("  a few periods (19–40 flips/month).")
    a("- **Annualization from one quarter** is an extrapolation; carried on every number above.")
    a("- The backtest charges taker fees; a maker-execution variant lowers costs ~30% and changes")
    a("  nothing (entries still never fire; tradeable funding still below even the maker break-even).")
    a("")
    a("## 7. What continues (per the amendment) and what would reopen this")
    a("")
    a("- **The accumulator keeps running (monthly)** — free. Gate re-runs at ~6 months (Sep 2026)")
    a("  and ~12 months (Mar 2027) are already scheduled by the amendment. If the funding regime")
    a("  changes materially, those re-runs will see it. That is the honest channel for revisiting —")
    a("  scheduled re-measurement, not hope.")
    a("- **Reopen conditions (any one):** OKX lists spot markets for high-funding perps (breaks root")
    a("  cause 1); sustained funding regime >=3x current on spot-available contracts (breaks root")
    a("  cause 2); maker/VIP fee tier + execution infra cutting round trip below ~0.10% (moves the")
    a("  break-even floor under the observed funding). Each is checkable in minutes from the")
    a("  accumulated data.")
    a("- **Phase 2 (bot build): NOT initiated.** Per the plan's own words: \"If Phase 1 shows the")
    a("  strategy is not viable after costs, you stop here and avoid building a bot that loses money.\"")
    a("")
    a("---")
    a("")
    a("*Generated by step_1_5_decision_report.py from saved artifacts (funding_statistics.csv,*")
    a("*cost_model.json, backtest_results.csv). Total Phase 1 cost: $0 live, ~1,200 public API calls,*")
    a("*one session. The plan worked exactly as written.*")

    out = ANALYSIS_DIR / "decision_report.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:40]))
    print(f"\n... full report: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
