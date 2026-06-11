"""Step 1.4 — Backtest on the LOCKED parameter grid (92-day re-scope).

Per plan §1.4 + AMENDMENT_92D_RESCOPE.md. Grid locked at commit a90dbb3
(320 combos); gates re-locked at 97d2cc5. Universe: spot-available
contracts only (no-spot exclusions recorded in cost_model.json — the
strategy is short perp + long spot and cannot exist without the spot leg).

Mechanics (no-lookahead):
- Decisions at each contract's own funding settlements.
- ENTER after observing rate(i) > entry_threshold: fills at settlement-i
  prices (the bar opening at i — the price right after the decision
  moment); funding collected from settlement i+1 onward (entering at i
  does not collect rate(i)).
- Each settlement j held-through: collect rate(j) x $1000, THEN evaluate
  exits with now-known data: rate(j) < exit_threshold, or hold age >=
  max_holding_days. Exit fills at settlement-j prices.
- Basis PnL is REAL: short-perp + long-spot PnL from actual perp and
  index settlement prices (not the assumption).
- Costs: ALL-TAKER + tiered slippage per cost_model.json (conservative);
  charged once per round trip on $1000 notional.
- Concurrency: global settlement timeline; up to max_concurrent
  positions; candidates ranked by funding rate desc; one position per
  contract at a time.
- Capital base (conservative): max_concurrent x $2000 (both legs fully
  funded, no leverage credit).

Outputs: analysis/backtest_results.csv (320 rows), equity PNG for best
cell, stdout summary.
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np

from config import (ANALYSIS_DIR, ENTRY_THRESHOLDS_PCT, EXIT_THRESHOLDS_PCT,
                    EQUITY_DIR, FUNDING_DIR, INDEX_DIR, MAX_CONCURRENT,
                    MAX_HOLDING_DAYS, META_DIR, PERP_DIR, POSITION_SIZE_USD)

NOTIONAL = POSITION_SIZE_USD  # $1000 per leg


def load_series(inst_id: str, uly: str) -> list[dict]:
    """Aligned settlement series: ts, rate(decimal), perp_open, index_open."""
    funding, perp, idx = {}, {}, {}
    for row in csv.DictReader((FUNDING_DIR / f"{inst_id}.csv").open(encoding="utf-8")):
        funding[int(row["funding_time_ms"])] = float(row["funding_rate"])
    for row in csv.DictReader((PERP_DIR / f"{inst_id}.csv").open(encoding="utf-8")):
        perp[int(row["ts_ms"])] = float(row["open"])
    p = INDEX_DIR / f"{uly}.csv"
    if p.exists():
        for row in csv.DictReader(p.open(encoding="utf-8")):
            idx[int(row["ts_ms"])] = float(row["open"])
    out = []
    for ts in sorted(funding):
        if ts in perp and ts in idx:
            out.append({"ts": ts, "rate": funding[ts], "perp": perp[ts], "index": idx[ts]})
    return out


def main() -> int:
    cost_model = json.load((ANALYSIS_DIR / "cost_model.json").open(encoding="utf-8"))
    contracts = list(csv.DictReader((META_DIR / "contracts.csv").open(encoding="utf-8")))
    tradeable = [r for r in contracts
                 if cost_model["per_contract"][r["inst_id"]]["spot_available"]]
    print(f"Step 1.4 — backtest: {len(tradeable)} tradeable contracts, "
          f"{len(ENTRY_THRESHOLDS_PCT)*len(EXIT_THRESHOLDS_PCT)*len(MAX_HOLDING_DAYS)*len(MAX_CONCURRENT)} combos")

    series = {}
    align_drops = {}
    for r in tradeable:
        s = load_series(r["inst_id"], r["underlying"])
        n_f = sum(1 for _ in (FUNDING_DIR / f"{r['inst_id']}.csv").open()) - 1
        align_drops[r["inst_id"]] = n_f - len(s)
        series[r["inst_id"]] = s
    dropped = {k: v for k, v in align_drops.items() if v > 0}
    if dropped:
        print(f"  settlements without matching price rows (skipped, recorded): {dropped}")

    rt_cost = {r["inst_id"]: cost_model["per_contract"][r["inst_id"]]["rt_taker_slip_pct"] / 100
               for r in tradeable}

    # global settlement timeline
    all_ts = sorted({pt["ts"] for s in series.values() for pt in s})
    pt_by_ts = {inst: {pt["ts"]: pt for pt in s} for inst, s in series.items()}

    results = []
    best = None
    for ze in ENTRY_THRESHOLDS_PCT:
        for zx in EXIT_THRESHOLDS_PCT:
            for hold_d in MAX_HOLDING_DAYS:
                for k in MAX_CONCURRENT:
                    capital = k * 2 * NOTIONAL
                    open_pos: dict[str, dict] = {}
                    closed = []
                    equity_curve = []
                    realized = 0.0
                    for ts in all_ts:
                        # 1) collect funding + evaluate exits for held positions
                        for inst in list(open_pos):
                            pt = pt_by_ts[inst].get(ts)
                            if pt is None:
                                continue
                            pos = open_pos[inst]
                            pos["funding_usd"] += pt["rate"] * NOTIONAL
                            age_d = (ts - pos["entry_ts"]) / 86_400_000
                            if (pt["rate"] * 100 < zx) or (age_d >= hold_d):
                                basis_pnl = (-(pt["perp"] - pos["perp0"]) / pos["perp0"]
                                             + (pt["index"] - pos["index0"]) / pos["index0"]) * NOTIONAL
                                net = pos["funding_usd"] + basis_pnl - rt_cost[inst] * NOTIONAL
                                realized += net
                                closed.append({"inst": inst, "net": net, "hold_d": age_d,
                                               "funding": pos["funding_usd"], "basis": basis_pnl,
                                               "cost": rt_cost[inst] * NOTIONAL,
                                               "exit_ts": ts})
                                del open_pos[inst]
                        # 2) entries
                        if len(open_pos) < k:
                            cands = []
                            for inst in series:
                                if inst in open_pos:
                                    continue
                                pt = pt_by_ts[inst].get(ts)
                                if pt and pt["rate"] * 100 > ze:
                                    cands.append((pt["rate"], inst, pt))
                            cands.sort(reverse=True)
                            for rate, inst, pt in cands[: k - len(open_pos)]:
                                open_pos[inst] = {"entry_ts": ts, "perp0": pt["perp"],
                                                  "index0": pt["index"], "funding_usd": 0.0}
                        # 3) MTM equity
                        mtm = 0.0
                        for inst, pos in open_pos.items():
                            pt = pt_by_ts[inst].get(ts)
                            if pt:
                                mtm += pos["funding_usd"] + \
                                       (-(pt["perp"] - pos["perp0"]) / pos["perp0"]
                                        + (pt["index"] - pos["index0"]) / pos["index0"]) * NOTIONAL
                        equity_curve.append((ts, capital + realized + mtm))

                    # force-close remainder at last available price (recorded)
                    forced = 0
                    for inst, pos in list(open_pos.items()):
                        pt = series[inst][-1]
                        basis_pnl = (-(pt["perp"] - pos["perp0"]) / pos["perp0"]
                                     + (pt["index"] - pos["index0"]) / pos["index0"]) * NOTIONAL
                        net = pos["funding_usd"] + basis_pnl - rt_cost[inst] * NOTIONAL
                        realized += net
                        closed.append({"inst": inst, "net": net,
                                       "hold_d": (pt["ts"] - pos["entry_ts"]) / 86_400_000,
                                       "funding": pos["funding_usd"], "basis": basis_pnl,
                                       "cost": rt_cost[inst] * NOTIONAL, "exit_ts": pt["ts"]})
                        forced += 1

                    eq = np.array([e for _, e in equity_curve]) if equity_curve else np.array([capital])
                    span_d = (all_ts[-1] - all_ts[0]) / 86_400_000
                    total_ret = realized / capital
                    ann_ret = total_ret * 365 / span_d
                    peak = np.maximum.accumulate(eq)
                    mdd = float(((peak - eq) / peak).max())
                    step_ret = np.diff(eq) / eq[:-1] if len(eq) > 2 else np.array([0.0])
                    sharpe = (float(step_ret.mean() / step_ret.std() * np.sqrt(3 * 365))
                              if step_ret.std() > 0 else 0.0)
                    # monthly split (re-scoped gate 4)
                    monthly = defaultdict(float)
                    for c in closed:
                        m = datetime.fromtimestamp(c["exit_ts"] / 1000, timezone.utc).strftime("%Y-%m")
                        monthly[m] += c["net"]
                    pos_months = sum(1 for v in monthly.values() if v > 0)
                    by_inst = defaultdict(float)
                    for c in closed:
                        by_inst[c["inst"]] += c["net"]
                    top_share = (max(by_inst.values()) / realized) if realized > 0 and by_inst else float("nan")
                    results.append({
                        "entry": ze, "exit": zx, "hold_d": hold_d, "k": k,
                        "trades": len(closed), "forced_open_at_end": forced,
                        "net_usd": round(realized, 2),
                        "ann_ret_pct": round(ann_ret * 100, 2),
                        "mdd_pct": round(mdd * 100, 2), "sharpe": round(sharpe, 2),
                        "win_rate": round(float(np.mean([c["net"] > 0 for c in closed])), 3) if closed else "",
                        "funding_usd": round(sum(c["funding"] for c in closed), 2),
                        "basis_usd": round(sum(c["basis"] for c in closed), 2),
                        "fees_usd": round(sum(c["cost"] for c in closed), 2),
                        "months_pos": f"{pos_months}/{len(monthly)}" if monthly else "0/0",
                        "top_contract_share": round(top_share, 2) if by_inst and realized > 0 else "",
                    })
                    if closed and (best is None or realized > best[0]):
                        best = (realized, results[-1], [e for e in equity_curve])

    with (ANALYSIS_DIR / "backtest_results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)

    traded = [r for r in results if r["trades"] > 0]
    profitable = [r for r in traded if r["net_usd"] > 0]
    print(f"\nCombos with >=1 trade: {len(traded)}/320; net-positive combos: {len(profitable)}/320")
    print(f"\nTop 10 combos by net PnL (span ~{(all_ts[-1]-all_ts[0])/86_400_000:.0f}d):")
    print(f"{'entry':>6} {'exit':>6} {'hold':>5} {'k':>3} {'trades':>6} {'net$':>9} "
          f"{'ann%':>7} {'mdd%':>6} {'sharpe':>6} {'mo+':>5} {'topshare':>8}")
    for r in sorted(traded, key=lambda r: r["net_usd"], reverse=True)[:10]:
        print(f"{r['entry']:>6} {r['exit']:>6} {r['hold_d']:>5} {r['k']:>3} {r['trades']:>6} "
              f"{r['net_usd']:>9.2f} {r['ann_ret_pct']:>7.2f} {r['mdd_pct']:>6.2f} "
              f"{r['sharpe']:>6.2f} {r['months_pos']:>5} {str(r['top_contract_share']):>8}")

    if best:
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            ts_l = [datetime.fromtimestamp(t / 1000, timezone.utc) for t, _ in best[2]]
            plt.figure(figsize=(10, 4))
            plt.plot(ts_l, [e for _, e in best[2]])
            b = best[1]
            plt.title(f"Best combo: entry>{b['entry']}% exit<{b['exit']}% hold<={b['hold_d']}d "
                      f"k={b['k']} | net ${b['net_usd']} ann {b['ann_ret_pct']}%")
            plt.ylabel("equity $"); plt.grid(alpha=0.3); plt.tight_layout()
            plt.savefig(EQUITY_DIR / "best_combo.png", dpi=110)
            print(f"\nEquity curve: analysis/equity_curves/best_combo.png")
        except Exception as e:
            print(f"chart skipped: {e}")
    print("Output: analysis/backtest_results.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
