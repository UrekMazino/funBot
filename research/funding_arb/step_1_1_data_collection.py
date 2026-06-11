"""Step 1.1 — Historical data collection.

Per okx_funding_arb_phase1_plan.md §1.1 and CONTEXT.md:
- Universe: USDT-margined SWAPs, 24h volume > $10M, listed >= 180 days,
  top 25 by USD volume
- Per contract: 365 days of funding-rate history + 8H perp candles +
  8H index candles (basis calculation)
- Rate-limited, resumable (skips contracts with complete CSVs),
  validated, quality-reported. No silent drops.

Run:  python step_1_1_data_collection.py   (from research/funding_arb/)
"""

from __future__ import annotations

import csv
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from config import (COLLECT_DAYS, EXPECTED_FUNDING_ROWS, FUNDING_DIR, INDEX_DIR,
                    LOGS_DIR, MAX_GAP_HOURS, META_DIR, MIN_24H_VOLUME_USD,
                    MIN_HISTORY_DAYS, PERP_DIR, TOP_N_CONTRACTS, FUNDING_TIMES_UTC)
from okx_client import OkxPublicClient

NOW_MS = int(time.time() * 1000)
CUTOFF_MS = NOW_MS - COLLECT_DAYS * 86_400_000


def select_universe(c: OkxPublicClient) -> list[dict]:
    insts = c.instruments_swap()
    ticks = {t["instId"]: t for t in c.tickers_swap()}
    rows = []
    for i in insts:
        if i.get("settleCcy") != "USDT" or i.get("state") != "live":
            continue
        inst_id = i["instId"]
        t = ticks.get(inst_id)
        if not t:
            continue
        try:
            list_time = int(i.get("listTime") or 0)
            last = float(t.get("last") or 0)
            vol_ccy = float(t.get("volCcy24h") or 0)  # base-currency volume
        except ValueError:
            continue
        usd_vol = vol_ccy * last
        age_days = (NOW_MS - list_time) / 86_400_000 if list_time else 0
        if usd_vol < MIN_24H_VOLUME_USD or age_days < MIN_HISTORY_DAYS:
            continue
        rows.append({
            "inst_id": inst_id, "underlying": i.get("uly", ""),
            "usd_vol_24h": round(usd_vol), "listed_days": round(age_days),
            "ct_val": i.get("ctVal", ""), "ct_mult": i.get("ctMult", ""),
            "min_size": i.get("minSz", ""), "lot_size": i.get("lotSz", ""),
        })
    rows.sort(key=lambda r: r["usd_vol_24h"], reverse=True)
    return rows[:TOP_N_CONTRACTS]


def paginate_to_cutoff(fetch_page, parse_ts, max_pages: int = 60) -> list:
    """Paginate older with `after` until cutoff or exhaustion. Returns raw rows."""
    out, after, pages = [], None, 0
    while pages < max_pages:
        page = fetch_page(after)
        if not page:
            break
        out.extend(page)
        oldest = min(parse_ts(r) for r in page)
        if oldest <= CUTOFF_MS or len(page) < 100:
            break
        after = oldest
        pages += 1
    return [r for r in out if parse_ts(r) >= CUTOFF_MS]


def collect_contract(c: OkxPublicClient, inst: dict) -> dict:
    inst_id, uly = inst["inst_id"], inst["underlying"]
    report = {"inst_id": inst_id}

    # funding rates
    f_path = FUNDING_DIR / f"{inst_id}.csv"
    if not f_path.exists():
        rows = paginate_to_cutoff(lambda a: c.funding_history_page(inst_id, a),
                                  lambda r: int(r["fundingTime"]))
        rows.sort(key=lambda r: int(r["fundingTime"]))
        with f_path.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["funding_time_ms", "funding_rate", "realized_rate"])
            for r in rows:
                w.writerow([r["fundingTime"], r["fundingRate"], r.get("realizedRate", "")])
    report["funding_rows"] = sum(1 for _ in f_path.open()) - 1

    def _at_funding_hour(ts_ms: int) -> bool:
        return datetime.fromtimestamp(ts_ms / 1000, timezone.utc).hour in FUNDING_TIMES_UTC

    # perp candles at funding settlements (4H bars filtered to 00/08/16 UTC —
    # OKX has no 8H bar; delta recorded in okx_client.py)
    p_path = PERP_DIR / f"{inst_id}.csv"
    if not p_path.exists():
        rows = paginate_to_cutoff(lambda a: c.candles_4h_page(inst_id, a),
                                  lambda r: int(r[0]))
        rows = [r for r in rows if r[8] == "1" and _at_funding_hour(int(r[0]))]
        rows.sort(key=lambda r: int(r[0]))
        with p_path.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ts_ms", "open", "high", "low", "close", "volume"])
            for r in rows:
                w.writerow([r[0], r[1], r[2], r[3], r[4], r[5]])
    report["perp_rows"] = sum(1 for _ in p_path.open()) - 1

    # index candles at funding settlements (basis leg)
    i_path = INDEX_DIR / f"{uly}.csv"
    if uly and not i_path.exists():
        rows = paginate_to_cutoff(lambda a: c.index_candles_4h_page(uly, a),
                                  lambda r: int(r[0]))
        if rows and len(rows[0]) > 5:
            rows = [r for r in rows if r[5] == "1"]
        rows = [r for r in rows if _at_funding_hour(int(r[0]))]
        rows.sort(key=lambda r: int(r[0]))
        with i_path.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ts_ms", "open", "high", "low", "close"])
            for r in rows:
                w.writerow([r[0], r[1], r[2], r[3], r[4]])
    report["index_rows"] = (sum(1 for _ in i_path.open()) - 1) if i_path.exists() else 0
    return report


def validate_contract(inst_id: str, listed_days: float) -> dict:
    """CONTEXT validation rules; failures recorded, never silently dropped."""
    issues = []
    f_path = FUNDING_DIR / f"{inst_id}.csv"
    rows = list(csv.DictReader(f_path.open(encoding="utf-8")))
    n = len(rows)
    expected_for_age = min(COLLECT_DAYS, listed_days) * 3
    lo, hi = EXPECTED_FUNDING_ROWS
    if listed_days >= COLLECT_DAYS and not (lo <= n <= hi):
        issues.append(f"funding_rows={n} outside [{lo},{hi}]")
    elif listed_days < COLLECT_DAYS and n < 0.9 * expected_for_age:
        issues.append(f"funding_rows={n} < 90% of age-expected {expected_for_age:.0f}")

    ts = [int(r["funding_time_ms"]) for r in rows]
    if ts != sorted(ts):
        issues.append("timestamps not monotonic")
    gaps = sum(1 for a, b in zip(ts, ts[1:]) if (b - a) > MAX_GAP_HOURS * 3_600_000)
    if gaps:
        issues.append(f"{gaps} gaps > {MAX_GAP_HOURS}h")
    if any(r["funding_rate"] in ("", None) for r in rows):
        issues.append("null funding_rate values")

    p_path = PERP_DIR / f"{inst_id}.csv"
    prows = list(csv.DictReader(p_path.open(encoding="utf-8")))
    misaligned = sum(1 for r in prows
                     if datetime.fromtimestamp(int(r["ts_ms"]) / 1000, timezone.utc).hour
                     not in FUNDING_TIMES_UTC)
    if misaligned:
        issues.append(f"{misaligned} perp candles not at funding hours")
    bad_ohlc = sum(1 for r in prows
                   if min(float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"])) <= 0)
    if bad_ohlc:
        issues.append(f"{bad_ohlc} non-positive OHLC rows")

    return {"inst_id": inst_id, "funding_rows": n, "perp_rows": len(prows),
            "earliest": datetime.fromtimestamp(ts[0] / 1000, timezone.utc).isoformat() if ts else "",
            "latest": datetime.fromtimestamp(ts[-1] / 1000, timezone.utc).isoformat() if ts else "",
            "issues": "; ".join(issues), "is_complete": not issues}


def main() -> int:
    log_path = LOGS_DIR / f"step_1_1_{time.strftime('%Y%m%d_%H%M%S')}.log"
    c = OkxPublicClient(log_path)
    print("Step 1.1 — data collection starting")
    try:
        universe = select_universe(c)
        print(f"Universe after filters (USDT-margined, >${MIN_24H_VOLUME_USD/1e6:.0f}M/24h, "
              f">={MIN_HISTORY_DAYS}d listed): top {len(universe)}")
        with (META_DIR / "contracts.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(universe[0].keys()))
            w.writeheader()
            w.writerows(universe)

        quality = []
        for i, inst in enumerate(universe, 1):
            print(f"  [{i:>2}/{len(universe)}] {inst['inst_id']} "
                  f"(${inst['usd_vol_24h']/1e6:.0f}M/24h, {inst['listed_days']}d)...", flush=True)
            collect_contract(c, inst)
            quality.append(validate_contract(inst["inst_id"], inst["listed_days"]))

        with (META_DIR / "data_quality.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(quality[0].keys()))
            w.writeheader()
            w.writerows(quality)

        complete = [q for q in quality if q["is_complete"]]
        print(f"\nQuality: {len(complete)}/{len(quality)} contracts fully clean")
        for q in quality:
            flag = "OK " if q["is_complete"] else "FLAG"
            print(f"  {flag} {q['inst_id']:<22} funding={q['funding_rows']:>5} "
                  f"perp={q['perp_rows']:>5} {q['issues']}")
        print(f"\nAPI calls: {c.calls}; log: {log_path.name}")
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
