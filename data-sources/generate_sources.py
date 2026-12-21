"""Generate every non-MySQL source system into data-sources/<system>/.

One seeded world, read from MySQL, drives all of them — so CRM, GA4, ads, ecom, ERP, WMS,
support, pricing, market and config agree with each other and with the operational orders.

Also repairs the operational reviews in place: the original scores were drawn independently
of delivery performance, so late and on-time orders both averaged 4.05 stars and UC10's
central claim was unprovable. Scores are recomputed from each order's actual lateness.

Usage:
    python data-sources/generate_sources.py                # all systems
    python data-sources/generate_sources.py --only ads,crm # a subset
    python data-sources/generate_sources.py --skip-reviews # leave MySQL reviews alone
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from generators import (
    ads,
    config,
    crm,
    ecom,
    erp,
    ga4,
    market,
    pricing,
    support,
    wms,
)
from generators._world import World, engine, load_world, rng
from sqlalchemy import text

# pricing must run before ecom (ecom prices lines against the promo calendar).
ORDER = [
    ("crm", crm.generate),
    ("ads", ads.generate),
    ("pricing", pricing.generate),
    ("ecom", ecom.generate),
    ("erp", erp.generate),
    ("wms", wms.generate),
    ("support", support.generate),
    ("ga4", ga4.generate),
    ("market", market.generate),
    ("config", config.generate),
]


def repair_reviews(w: World) -> None:
    """Make review score a function of delivery lateness (UC10's causal claim).

    Was: scores drawn independently -> late 4.046 vs on-time 4.05, i.e. no signal at all.
    Now: score decays with days late, so the relationship is real and measurable.
    """
    r = rng("reviews")
    updates = []
    for o in w.orders:
        late = w.days_late(o)
        if late is None:
            continue
        score = 4.8 - min(3.4, max(0.0, late) * 0.30) - r.uniform(0, 0.6)
        updates.append((max(1, min(5, round(score))), o["order_id"]))

    if not updates:
        print("  no delivered orders to repair")
        return
    with engine().begin() as conn:
        conn.execute(text("""
            UPDATE order_reviews SET review_score = :score WHERE order_id = :oid
        """), [{"score": s, "oid": o} for s, o in updates])
    print(f"  repaired {len(updates):,} review scores (now correlated with lateness)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated subset of systems")
    ap.add_argument("--skip-reviews", action="store_true")
    args = ap.parse_args()

    w = load_world()

    if not args.skip_reviews:
        print("[reviews] repairing scores to correlate with delivery lateness...")
        repair_reviews(w)

    wanted = set(args.only.split(",")) if args.only else None
    for name, fn in ORDER:
        if wanted and name not in wanted:
            continue
        print(f"[{name}]")
        fn(w)

    print("\nDone — sources written under data-sources/<system>/")


if __name__ == "__main__":
    main()
