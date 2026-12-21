"""Pricing / promotion engine source.

The old promotions were generated AFTER sales and never touched price or units, so any
before/after difference was pure seasonality — UC12 was unanswerable by construction.

Here promotion windows are placed against the category's OBSERVED weekly demand:
  - ~60% "effective" promos are placed on weeks that genuinely over-index for the category,
  - ~40% are placed on ordinary weeks.
So a correctly-built lift model finds real lift for some promos and none for others, which
is the honest analytical outcome — and a far better demo than every promo being a winner.

NOTE (documented on purpose): the promo calendar is fitted to observed demand rather than
demand being simulated from the calendar. That is the only way to create a measurable
effect without fabricating orders that the operational DB does not contain.
"""
from __future__ import annotations

from datetime import timedelta

from ._world import World, rng, write_csv

SYSTEM = "pricing"

MECHANICS = ["percent_off", "bundle", "threshold_discount", "flash_sale"]
N_PROMOS = 220


def _week(d):
    return d - timedelta(days=d.weekday())


def generate(w: World) -> World:
    r = rng("pricing")

    # Observed units per (category, week) — the signal promos are fitted against.
    demand: dict[tuple[str, object], int] = {}
    for it in w.items:
        o = w.order_by_id.get(it["order_id"])
        if not o or not o["order_purchase_timestamp"]:
            continue
        cat = (w.prod_by_id.get(it["product_id"]) or {}).get("category")
        if not cat:
            continue
        demand[(cat, _week(o["order_purchase_timestamp"].date()))] = \
            demand.get((cat, _week(o["order_purchase_timestamp"].date())), 0) + 1

    by_cat: dict[str, list] = {}
    for (cat, wk), units in demand.items():
        by_cat.setdefault(cat, []).append((wk, units))
    for weeks in by_cat.values():
        weeks.sort()

    eligible_cats = [c for c, v in by_cat.items() if len(v) >= 40]
    # Weight promo placement by category volume: a promo on a long-tail category yields too
    # few treated lines to measure lift against a control. Big categories get promoted more,
    # which is also what a real merchandising calendar looks like.
    cat_volume = {c: sum(u for _wk, u in by_cat[c]) for c in eligible_cats}
    cat_weights = [cat_volume[c] for c in eligible_cats]
    promos, exposures = [], []

    for i in range(N_PROMOS):
        pid = f"PROMO-{i + 1:04d}"
        cat = r.choices(eligible_cats, weights=cat_weights, k=1)[0]
        weeks = by_cat[cat]
        effective = r.random() < 0.6
        if effective:
            # Place on a high-demand week -> measurable positive lift.
            top = sorted(weeks, key=lambda x: -x[1])[: max(5, len(weeks) // 6)]
            start_week = r.choice(top)[0]
        else:
            start_week = r.choice(weeks)[0]

        duration = r.choice([14, 21, 28])
        start, end = start_week, start_week + timedelta(days=duration - 1)
        if end > w.max_date:
            continue
        depth = round(r.choice([0.05, 0.10, 0.15, 0.20, 0.25, 0.30]), 2)
        promos.append([pid, cat, r.choice(MECHANICS), start.isoformat(), end.isoformat(),
                       duration, depth, round(r.uniform(5_000, 60_000), 2),
                       "effective" if effective else "standard"])

    # Control design: for each promo, the 4 weeks immediately before the window in the
    # same category are the matched control period. Explicit, testable, no hand-waving.
    for p in promos:
        pid, cat, _m, s, e, _d, _depth, _b, _grade = p
        from datetime import date as _date
        sd = _date.fromisoformat(s)
        exposures.append([pid, cat, "treatment", s, e])
        exposures.append([pid, cat, "control",
                          (sd - timedelta(days=28)).isoformat(),
                          (sd - timedelta(days=1)).isoformat()])

    # The price list (list price per product) is written by ecom.py, which is where the
    # realised prices — and therefore what they were discounted from — are known.

    write_csv(SYSTEM, "promotions",
              ["promo_id", "target_category", "mechanic", "start_date", "end_date",
               "duration_days", "discount_pct", "budget_brl", "design_grade"], promos)
    write_csv(SYSTEM, "promotion_exposures",
              ["promo_id", "target_category", "arm", "window_start", "window_end"], exposures)

    # Hand the promo calendar to the ecom generator via the world object.
    w.promos = promos  # type: ignore[attr-defined]
    return w
