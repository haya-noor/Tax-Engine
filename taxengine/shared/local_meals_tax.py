"""A local tax on restaurant meals, set by each city or town, in a state with one rate
for everything else (Massachusetts: a 0.75% local meals excise in the towns that adopt it).

The state's folder holds two files:

    meals_tax.csv   town,rate,effective    the towns that charge it, from the state
    zip_towns.csv   zip,towns               the towns each ZIP code reaches into, largest
                                            first ("01002,Amherst;Pelham;Shutesbury")

The town is the address's city when it names a town the ZIP reaches into (a ZIP can
cover several towns), else the town that covers most of the ZIP. A ZIP with no towns
listed (a PO box ZIP) uses the address's city if it names a town. When no town is
found, the highest rate is charged, so the tax is never under-collected by guessing.
"""

import csv
from datetime import date
from decimal import Decimal
from pathlib import Path


class LocalMealsTax:
    def __init__(self, folder, source, today=date.today):
        folder = Path(folder)
        self.source = source            # where meals_tax.csv comes from
        self.today = today
        with open(folder / "meals_tax.csv", newline="", encoding="utf-8") as f:
            self.rates = {r["town"].lower(): (Decimal(r["rate"]), date.fromisoformat(r["effective"]))
                          for r in csv.DictReader(f)}
        with open(folder / "zip_towns.csv", newline="", encoding="utf-8") as f:
            self.zip_towns = {r["zip"]: r["towns"].split(";") for r in csv.DictReader(f)}
        self.towns = {t.lower(): t for towns in self.zip_towns.values() for t in towns}

    def town_for(self, zip5, city=""):
        """The town an address is in, or None when neither its ZIP nor its city says."""
        towns = self.zip_towns.get(zip5, [])
        city = (city or "").strip().lower()
        for town in towns:
            if town.lower() == city:
                return town
        if towns:
            return towns[0]
        return self.towns.get(city)

    def rate_for(self, town):
        """The town's meals tax rate in effect today: 0 where it has none, the highest
        rate when the town is unknown (None)."""
        today = self.today()
        if town is None:
            return max((r for r, effective in self.rates.values() if effective <= today), default=Decimal(0))
        rate, effective = self.rates.get(town.lower(), (Decimal(0), date.max))
        return rate if effective <= today else Decimal(0)
