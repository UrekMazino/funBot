"""Step 1.2 — Funding rate statistics (re-scoped 92-day window).

Per plan §1.2 + AMENDMENT_92D_RESCOPE.md. Pure computation on disk CSVs
(no API). Units: funding rates reported in PERCENT per period.

Correctness note: annualization uses each contract's ACTUAL funding
interval (detected from median timestamp gap — OKX runs 8h standard but
4h on some contracts), not a hardcoded 3/day.

Outputs: analysis/funding_statistics.csv + stdout summary + regime split.
"""

from __future__ import annotations

import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from config import ANALYSIS_DIR, FUNDING_DIR, INDEX_DIR, META_DIR

THRESHOLDS_PCT = [0.01, 0.02, 0.03, 0.05, 0.10]   # % per period (plan grid)


def load_funding(inst_id: str) -> tuple[np.ndarray, np.ndarray]:
    path = FUNDING_DIR / f"{inst_id}.csv"
    ts, rates = [], []
    with path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            try:
                ts.append(int(row["funding_time_ms"]))
                rates.append(float(row["funding_rate"]) * 100.0)  # -> percent
            except ValueError:
                continue
    return np.array(ts), np.array(rates)


def max_streak(mask: np.ndarray) -> int:
    best = cur = 0
    for m in mask:
        cur = cur + 1 if m else 0
        best = max(best, cur)
    return best


def main() -> int:
    contracts = list(csv.DictReader((META_DIR / "contracts.csv").open(encoding="utf-8")))
    print(f"Step 1.2 — funding statistics on {len(contracts)} contracts (92-day window)")

    # BTC regime classification (30d MA on index closes; re-scoped from plan's 3mo MA)
    btc_idx = INDEX_DIR / "BTC-USDT.csv"
    regime_by_ts: dict[int, str] = {}
    if btc_idx.exists():
        rows = list(csv.DictReader(btc_idx.open(encoding="utf-8")))
        its = np.array([int(r["ts_ms"]) for r in rows])
        icl = np.array([float(r["close"]) for r in rows])
        win = 90  # 30 days x 3 settlements
        for i in range(len(its)):
            lo = max(0, i - win)
            ma = icl[lo:i + 1].mean()
            c = icl[i]
            regime_by_ts[its[i]] = "up" if c > ma * 1.01 else ("down" if c < ma * 0.99 else "side")

    out_rows = []
    regime_pool: dict[str, list[float]] = {"up": [], "down": [], "side": []}
    for inst in contracts:
        inst_id = inst["inst_id"]
        ts, r = load_funding(inst_id)
        if len(r) < 30:
            out_rows.append({"inst_id": inst_id, "n_periods": len(r), "note": "TOO-FEW-ROWS"})
            continue
        gaps_h = np.diff(ts) / 3_600_000
        interval_h = float(np.median(gaps_h))
        periods_per_year = 24.0 / interval_h * 365.0

        pos = r > 0
        stats = {
            "inst_id": inst_id,
            "n_periods": len(r),
            "interval_h": round(interval_h, 1),
            "span_days": round((ts[-1] - ts[0]) / 86_400_000, 1),
            "mean_pct": round(float(r.mean()), 5),
            "median_pct": round(float(np.median(r)), 5),
            "std_pct": round(float(r.std()), 5),
            "min_pct": round(float(r.min()), 5),
            "max_pct": round(float(r.max()), 5),
            "pct_positive": round(float(pos.mean()) * 100, 1),
            "annualized_mean_pct": round(float(r.mean()) * periods_per_year, 2),
            "max_pos_streak": max_streak(pos),
            "max_neg_streak": max_streak(~pos),
            "flips_per_month": round(float(np.sum(np.diff(pos.astype(int)) != 0))
                                     / ((ts[-1] - ts[0]) / 86_400_000) * 30, 1),
        }
        for t in THRESHOLDS_PCT:
            above = r > t
            cap = float(above.mean())
            avg_above = float(r[above].mean()) if above.any() else 0.0
            stats[f"capture_at_{t}"] = round(cap * 100, 1)
            stats[f"ann_if_above_{t}"] = round(avg_above * periods_per_year * cap, 2)
        out_rows.append(stats)

        for t_ms, rate in zip(ts, r):
            reg = regime_by_ts.get(int(t_ms))
            if reg:
                regime_pool[reg].append(rate)

    keys = max(out_rows, key=len).keys()
    with (ANALYSIS_DIR / "funding_statistics.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(keys), extrasaction="ignore")
        w.writeheader()
        w.writerows(out_rows)

    ranked = sorted([r for r in out_rows if "mean_pct" in r],
                    key=lambda r: r["annualized_mean_pct"], reverse=True)
    print(f"\n{'contract':<22} {'int_h':>5} {'mean%':>9} {'ann%':>7} {'%pos':>6} "
          f"{'flips/mo':>8} {'maxneg':>6} {'cap@0.01':>8} {'ann@0.01':>8}")
    for r in ranked:
        print(f"{r['inst_id']:<22} {r['interval_h']:>5} {r['mean_pct']:>9.5f} "
              f"{r['annualized_mean_pct']:>7.2f} {r['pct_positive']:>6.1f} "
              f"{r['flips_per_month']:>8.1f} {r['max_neg_streak']:>6} "
              f"{r['capture_at_0.01']:>8.1f} {r['ann_if_above_0.01']:>8.2f}")

    sustained = [r for r in ranked if r["pct_positive"] > 60]
    print(f"\nContracts with > 60% positive periods (gate 5 needs >= 5): {len(sustained)}")
    print(f"  {[r['inst_id'] for r in sustained]}")

    print("\nBTC-regime split of pooled funding (re-scoped 30d-MA classification):")
    for reg, vals in regime_pool.items():
        if vals:
            v = np.array(vals)
            print(f"  {reg:<5} n={len(v):>5}  mean {v.mean():+.5f}%  median {np.median(v):+.5f}%")
    print("\nOutput: analysis/funding_statistics.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
