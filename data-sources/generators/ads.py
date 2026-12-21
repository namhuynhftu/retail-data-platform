"""Ad platform source (stands in for Google Ads / Meta / TikTok Insights APIs).

Fixes two defects the evaluation found in the old drop-file campaign data:
  1. spend carries a REAL daily business date (the old lake partition collision collapsed
     every row onto one ingestion date),
  2. spend carries a target GEOGRAPHY, without which UC11's "high demand, low spend"
     question cannot be computed at all.

Spend is also bounded by budget, and the channel encoded in the campaign name always
matches the channel column — both were incoherent before.
"""
from __future__ import annotations

from datetime import timedelta

from ._world import AD_CHANNELS, BR_STATES, World, rng, write_csv

SYSTEM = "ads"

OBJECTIVES = ["acquisition", "retention", "seasonal", "brand", "clearance"]
N_CAMPAIGNS = 120


def generate(w: World) -> None:
    r = rng("ads")
    span = (w.max_date - w.min_date).days

    # Order volume per (state, day) — spend is steered toward states that actually buy,
    # with a deliberate under-served set left behind for UC11 to discover.
    state_share: dict[str, int] = {}
    for o in w.orders:
        state_share[w.order_state(o)] = state_share.get(w.order_state(o), 0) + 1
    total_orders = sum(state_share.values()) or 1
    ranked = sorted(state_share, key=state_share.get, reverse=True)
    # PLANTED SCENARIO: these three states get deliberately starved of spend relative to
    # their demand, so UC11's opportunity analysis has a real answer to find.
    starved = set(ranked[3:6])

    campaigns, spends, targets = [], [], []
    # Every 4th campaign is deliberately anchored to the most recent 45 days so the trailing
    # windows an exec actually asks about always have live spend to report on.
    for i in range(N_CAMPAIGNS):
        cid = f"CMP-{i + 1:04d}"
        channel = r.choice(AD_CHANNELS)
        objective = r.choice(OBJECTIVES)
        category = r.choice(w.categories)
        length = r.choice([14, 21, 30, 45, 60, 90])
        # Campaigns must reach the data edge. Capping the START at span-60 left the last
        # ~2 months with no spend at all, so any trailing-30-day ROAS question answered
        # "-100%" — an artefact of the generator, not a business fact.
        if i % 4 == 0:
            start = w.max_date - timedelta(days=r.randint(10, 45))
        else:
            start = w.min_date + timedelta(days=r.randint(0, max(1, span - 1)))
        end = min(start + timedelta(days=length), w.max_date)
        budget = round(r.uniform(8_000, 120_000), 2)
        # Name encodes the SAME channel as the channel column (was inconsistent before).
        name = f"{objective.title()} {category.replace('_', ' ').title()} [{channel}]"
        campaigns.append([cid, name, objective, channel, category,
                          start.isoformat(), end.isoformat(), budget])

        # Geo targeting: 3-6 states per campaign, weighted to real demand.
        pool = [s for s in ranked[:18]] or BR_STATES[:10]
        geo = r.sample(pool, k=min(len(pool), r.randint(3, 6)))
        weights = [max(0.05, state_share.get(s, 0) / total_orders) for s in geo]
        if sum(weights) == 0:
            weights = [1.0] * len(geo)
        wsum = sum(weights)
        for s, wt in zip(geo, weights):
            targets.append([cid, s, round(wt / wsum, 4)])

        days = (end - start).days + 1
        # Spend the budget across the window, never exceeding it (was 90/100 over budget).
        planned = budget * r.uniform(0.72, 0.98)
        for d in range(days):
            day = start + timedelta(days=d)
            # Weekly seasonality + a ramp so the series is not flat noise.
            dow = 1.0 + (0.18 if day.weekday() < 5 else -0.22)
            ramp = 0.7 + 0.6 * (d / max(1, days - 1))
            for s, wt in zip(geo, weights):
                share = wt / wsum
                geo_penalty = 0.35 if s in starved else 1.0
                spend = planned / days * share * dow * ramp * geo_penalty * r.uniform(0.85, 1.15)
                if spend <= 0.5:
                    continue
                impressions = int(spend * r.uniform(90, 260))
                clicks = int(impressions * r.uniform(0.008, 0.035))
                conversions = int(clicks * r.uniform(0.012, 0.06))
                spends.append([
                    f"SPD-{cid}-{s}-{day.isoformat()}", cid, channel, category, s,
                    day.isoformat(), round(spend, 2), impressions, clicks, conversions,
                ])

    write_csv(SYSTEM, "ads_campaigns",
              ["campaign_id", "campaign_name", "objective", "channel", "product_category",
               "start_date", "end_date", "budget_brl"], campaigns)
    write_csv(SYSTEM, "ads_campaign_targets",
              ["campaign_id", "target_state", "planned_share"], targets)
    write_csv(SYSTEM, "ads_daily_stats",
              ["spend_id", "campaign_id", "channel", "product_category", "state",
               "spend_date", "spend_brl", "impressions", "clicks", "conversions"], spends)

    # ── attribution: link real orders to campaigns live on that date in that state ──
    by_key: dict[tuple[str, str], list[str]] = {}
    for c in campaigns:
        cid, _n, _o, _ch, _cat, s, _e, _b = c
        for t in targets:
            if t[0] == cid:
                by_key.setdefault((t[1], s[:7]), []).append(cid)

    live: dict[str, tuple] = {c[0]: (c[5], c[6]) for c in campaigns}
    geo_of: dict[str, set] = {}
    for cid, st, _wt in targets:
        geo_of.setdefault(cid, set()).add(st)

    attribution = []
    for o in w.orders:
        ts = o["order_purchase_timestamp"]
        if not ts or r.random() > 0.42:
            continue
        d, st = ts.date().isoformat(), w.order_state(o)
        eligible = [cid for cid, (s, e) in live.items() if s <= d <= e and st in geo_of.get(cid, ())]
        if not eligible:
            continue
        # Single-touch last-click with an explicit weight, so weights sum to 1 per order.
        cid = r.choice(eligible)
        # One last-click touch per order, so the id is the order id: weights then sum to
        # exactly 1.0 per order no matter how many times the extract is regenerated.
        attribution.append([f"ATT-{o['order_id']}", o["order_id"], cid,
                            "last_click", 1.0, d, st])

    write_csv(SYSTEM, "ads_attribution",
              ["attribution_id", "order_id", "campaign_id", "attribution_model",
               "attribution_weight", "touch_date", "state"], attribution)
