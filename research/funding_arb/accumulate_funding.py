"""Forward accumulator — idempotent top-up of funding/perp/index CSVs.

Per AMENDMENT_92D_RESCOPE.md: OKX retains only ~92 days of funding history,
so this script must run AT LEAST MONTHLY to accumulate toward 12 months
without gaps. Running it more often is harmless (dedupes by timestamp).

What it does per contract in data/metadata/contracts.csv:
- fetches recent funding rates / 4H candles (filtered to settlement hours)
- appends only rows newer than the latest already on disk
- reports per-contract rows added + total span now held

Run:  python accumulate_funding.py     (from research/funding_arb/)
"""

from __future__ import annotations

import csv
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from config import FUNDING_DIR, INDEX_DIR, LOGS_DIR, META_DIR, PERP_DIR, FUNDING_TIMES_UTC
from okx_client import OkxPublicClient


def latest_ts(path: Path, col: str) -> int:
    if not path.exists():
        return 0
    last = 0
    with path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            try:
                last = max(last, int(row[col]))
            except (KeyError, ValueError):
                continue
    return last


def fetch_newer(fetch_page, parse_ts, newer_than_ms: int, max_pages: int = 30) -> list:
    """Paginate from newest backward; stop once we reach already-held data."""
    out, after, pages = [], None, 0
    while pages < max_pages:
        page = fetch_page(after)
        if not page:
            break
        fresh = [r for r in page if parse_ts(r) > newer_than_ms]
        out.extend(fresh)
        if len(fresh) < len(page) or len(page) < 100:
            break
        after = min(parse_ts(r) for r in page)
        pages += 1
    out.sort(key=parse_ts)
    return out


def at_funding_hour(ts_ms: int) -> bool:
    return datetime.fromtimestamp(ts_ms / 1000, timezone.utc).hour in FUNDING_TIMES_UTC


def main() -> int:
    contracts_csv = META_DIR / "contracts.csv"
    if not contracts_csv.exists():
        print("ERR: run step_1_1_data_collection.py first")
        return 1
    contracts = list(csv.DictReader(contracts_csv.open(encoding="utf-8")))
    log_path = LOGS_DIR / f"accumulate_{time.strftime('%Y%m%d_%H%M%S')}.log"
    c = OkxPublicClient(log_path)
    print(f"Accumulator — topping up {len(contracts)} contracts")
    try:
        total_added = 0
        spans = []
        for inst in contracts:
            inst_id, uly = inst["inst_id"], inst["underlying"]

            # funding
            f_path = FUNDING_DIR / f"{inst_id}.csv"
            have = latest_ts(f_path, "funding_time_ms")
            rows = fetch_newer(lambda a: c.funding_history_page(inst_id, a),
                               lambda r: int(r["fundingTime"]), have)
            if rows:
                with f_path.open("a", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    for r in rows:
                        w.writerow([r["fundingTime"], r["fundingRate"], r.get("realizedRate", "")])
            n_f = len(rows)

            # perp candles (settlement-hour 4H bars)
            p_path = PERP_DIR / f"{inst_id}.csv"
            have_p = latest_ts(p_path, "ts_ms")
            prows = fetch_newer(lambda a: c.candles_4h_page(inst_id, a),
                                lambda r: int(r[0]), have_p)
            prows = [r for r in prows if r[8] == "1" and at_funding_hour(int(r[0]))]
            if prows:
                with p_path.open("a", newline="", encoding="utf-8") as f:
                    w = csv.writer(f)
                    for r in prows:
                        w.writerow([r[0], r[1], r[2], r[3], r[4], r[5]])

            # index candles
            i_path = INDEX_DIR / f"{uly}.csv"
            if uly:
                have_i = latest_ts(i_path, "ts_ms")
                irows = fetch_newer(lambda a: c.index_candles_4h_page(uly, a),
                                    lambda r: int(r[0]), have_i)
                if irows and len(irows[0]) > 5:
                    irows = [r for r in irows if r[5] == "1"]
                irows = [r for r in irows if at_funding_hour(int(r[0]))]
                if irows:
                    with i_path.open("a", newline="", encoding="utf-8") as f:
                        w = csv.writer(f)
                        for r in irows:
                            w.writerow([r[0], r[1], r[2], r[3], r[4]])

            total_added += n_f
            first = latest_ts(f_path, "funding_time_ms")  # latest
            # earliest for span
            with f_path.open(encoding="utf-8") as f:
                rd = list(csv.DictReader(f))
                earliest = int(rd[0]["funding_time_ms"]) if rd else 0
            span_d = (first - earliest) / 86_400_000 if earliest else 0
            spans.append(span_d)
            print(f"  {inst_id:<22} +{n_f:>3} funding rows; span now {span_d:5.1f}d")

        print(f"\nTotal funding rows added: {total_added}")
        if spans:
            print(f"Median span held: {sorted(spans)[len(spans)//2]:.1f}d "
                  f"(6-month gate re-run at ~183d; 12-month at ~365d)")
        print(f"API calls: {c.calls}; log: {log_path.name}")
        print("REMINDER: run at least monthly — the API retains only ~92 days.")
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
