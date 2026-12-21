"""Market data source (stands in for Census / Nielsen / a bought market panel).

Supplies the PENETRATION DENOMINATOR. Without population and addressable-market figures,
UC11 can only rank historical growth — it cannot say where the white space is, which is
the entire point of the use case.
"""
from __future__ import annotations

from ._world import STATE_POPULATION, World, rng, write_csv

SYSTEM = "market"


def generate(w: World) -> None:
    r = rng("market")
    rows, logistics = [], []

    for month in w.month_starts():
        for state, pop in STATE_POPULATION.items():
            households = int(pop / 3.1)
            # Online-shopping households grow steadily over the window.
            years_in = (month.year - w.min_date.year) + (month.month - w.min_date.month) / 12
            adoption = min(0.62, 0.28 + 0.05 * years_in) * r.uniform(0.92, 1.08)
            addressable = int(households * adoption)
            # Category market size, in BRL, for the month.
            market_sales = addressable * r.uniform(38, 92)
            rows.append([month.isoformat(), state, pop, households, addressable,
                         round(market_sales, 2), round(r.uniform(0.15, 0.62), 3),
                         r.randint(3, 40)])

    for state, pop in STATE_POPULATION.items():
        logistics.append([state,
                          round(r.uniform(6.5, 28.0), 2),      # cost to serve per order
                          r.randint(1, 7),                      # transit days from hub
                          round(r.uniform(0.55, 0.99), 3),      # serviceable coverage
                          1 if pop > 5_000_000 else 0])         # hub present

    write_csv(SYSTEM, "market_geography_monthly",
              ["month_start", "state", "population", "households", "addressable_customers",
               "market_sales_brl", "competitor_density_index", "competitor_count"], rows)
    write_csv(SYSTEM, "market_logistics_cost",
              ["state", "cost_to_serve_brl", "transit_days_from_hub",
               "serviceable_coverage", "has_hub"], logistics)
