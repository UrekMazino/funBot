"""Step 1.3 — Cost model + break-even analysis + spot-leg availability.

Per plan §1.3 / CONTEXT defaults. Backtest (1.4) gates on the ALL-TAKER
model (conservative — resists GO, correct lock direction); maker reported
as sensitivity. Basis PnL in 1.4 uses REAL settlement prices, so the
CONTEXT basis assumption serves as sensitivity only.

Also records the spot-leg availability check (live SPOT instruments):
contracts without a spot market CANNOT be traded by this strategy
(short perp + long spot) and are excluded with reason — not silently.

Output: analysis/cost_model.json + stdout break-even table.
"""

from __future__ import annotations

import csv
import json
import sys

import certifi
import httpx

from config import ANALYSIS_DIR, FEES, META_DIR, SLIPPAGE_BY_TIER, BASIS_CHANGE_PER_HOLD


def main() -> int:
    contracts = list(csv.DictReader((META_DIR / "contracts.csv").open(encoding="utf-8")))

    # spot availability (one public call)
    c = httpx.Client(verify=certifi.where(), timeout=20)
    spot = c.get("https://www.okx.com/api/v5/public/instruments",
                 params={"instType": "SPOT"}).json()["data"]
    spot_ids = {s["instId"] for s in spot if s.get("state") == "live"}
    for r in contracts:
        r["spot_available"] = r["underlying"] in spot_ids
    no_spot = [r["inst_id"] for r in contracts if not r["spot_available"]]

    # slippage tier by volume rank (CONTEXT)
    ranked = sorted(contracts, key=lambda r: float(r["usd_vol_24h"]), reverse=True)
    tier = {}
    for i, r in enumerate(ranked):
        base = r["inst_id"].split("-")[0]
        if base in ("BTC", "ETH"):
            tier[r["inst_id"]] = "btc_eth"
        elif i < 10:
            tier[r["inst_id"]] = "top10"
        else:
            tier[r["inst_id"]] = "top25"

    # round-trip cost % (open+close, both legs)
    rt_taker = 2 * (FEES["perp_taker"] + FEES["spot_taker"])     # 0.30%
    rt_maker = 2 * (FEES["perp_maker"] + FEES["spot_maker"])     # 0.20%

    def rt_with_slip(inst_id: str, fee_rt: float) -> float:
        return fee_rt + 4 * SLIPPAGE_BY_TIER[tier[inst_id]]

    model = {
        "fees": FEES,
        "rt_fee_taker_pct": rt_taker * 100,
        "rt_fee_maker_pct": rt_maker * 100,
        "slippage_per_fill_by_tier_pct": {k: v * 100 for k, v in SLIPPAGE_BY_TIER.items()},
        "basis_assumption_pct": {k: v * 100 for k, v in BASIS_CHANGE_PER_HOLD.items()},
        "basis_note": "backtest uses REAL settlement prices for basis PnL; assumption is sensitivity only",
        "gate_model": "ALL-TAKER + tiered slippage (conservative; maker = sensitivity)",
        "per_contract": {
            r["inst_id"]: {
                "tier": tier[r["inst_id"]],
                "rt_taker_slip_pct": round(rt_with_slip(r["inst_id"], rt_taker) * 100, 4),
                "rt_maker_slip_pct": round(rt_with_slip(r["inst_id"], rt_maker) * 100, 4),
                "spot_available": r["spot_available"],
            } for r in contracts
        },
        "no_spot_excluded": no_spot,
    }
    with (ANALYSIS_DIR / "cost_model.json").open("w", encoding="utf-8") as f:
        json.dump(model, f, indent=2)

    print("Step 1.3 — cost model")
    print(f"  Round-trip fees: taker {rt_taker*100:.2f}%  maker {rt_maker*100:.2f}%")
    print(f"  NO-SPOT exclusions (cannot run short-perp+long-spot): {no_spot}")
    print(f"  Tradeable universe: {sum(1 for r in contracts if r['spot_available'])}/25")

    print("\n  Break-even funding (taker+slip, mid-tier 0.03%/fill -> RT 0.42%) by holding period:")
    rt_mid = rt_taker + 4 * SLIPPAGE_BY_TIER["top10"]
    for days in (1, 3, 7, 14, 30):
        be_per_period = rt_mid / (days * 3) * 100          # % per 8h period
        be_annualized = rt_mid * 365 / days * 100          # % annualized
        print(f"    hold {days:>2}d: break-even {be_per_period:.4f}%/8h "
              f"(= {be_annualized:.1f}% annualized funding needed)")
    print("\n  Output: analysis/cost_model.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
