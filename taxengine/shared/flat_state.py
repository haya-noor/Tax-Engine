"""A state whose sales tax rate is set in statute, with no rate files to read.

Connecticut, Maine, Maryland, Massachusetts, Mississippi, Texas, Alabama (for remote sellers),
Idaho and DC set their rate in statute and have no county or city sales taxes the state collects, so the rate lives
in the state's __init__.py with the law it comes from, and the only lookup is whether a ZIP code is in the state:

    from pathlib import Path
    from ...shared.flat_state import FlatState

    SETUP = FlatState("CT", "Connecticut", "0.0635", Path(__file__).resolve().parent,
                      zip_prefixes=("06",), source="Conn. Gen. Stat. 12-408(1)")

A rate the law has already set to change on a date is listed with rate_changes
(DC: rate_changes=(("2027-10-01", "0.07"),)), and applies from that day on. Categories
with a rate of their own (meals in Connecticut) say so in taxability.csv ("at 7.35%").
A local tax set by place (taxengine/shared/local_tax.py) is local_tax when it applies to
every taxable sale (Pennsylvania's county taxes) and meals_tax when only meals pay it
(Massachusetts towns). A lower state rate for some categories (the "reduced" rule) is
reduced_rate, plus the place's own reduced rate in the local tax's file (groceries pay no
state tax in Virginia and South Carolina, but 1% local in Virginia and 0% to 2% by county
in South Carolina). A cap on the local tax per item is single_article (Florida's surtax
taxes only the first $5,000 of each item). A local tax with one rate everywhere is
statewide_local, a (rate, name) pair (the 1.75% single local use tax Texas lets remote
sellers charge in place of each place's own). taxengine/states/__init__.py then registers SETUP like any other state.
"""

from datetime import date
from decimal import Decimal
from pathlib import Path

from dataclasses import replace

from .tax_calculator import RateRow, split_zip


class FlatState:
    """Has what taxengine/states/ expects of a state: STATE, NAME, TAXABILITY_FILE and
    address_resolver().

    rate: the general rate (before any rate_changes); source: the law that sets it.
    rate_changes: (ISO date, rate) pairs for changes already in law; each applies from its date.
    local_tax: a LocalTax that places add to every taxable sale (Pennsylvania's counties).
    meals_tax: a LocalTax that places add to meals only (Massachusetts towns).
    reduced_rate: the state rate for "reduced" categories; places add their reduced rate.
    single_article: a SingleArticleCap on the local tax per item (Florida), or None.
    statewide_local: (rate, name) of a local tax with one rate everywhere (Texas), or None.
    zip_prefixes: the ZIP code prefixes USPS gives the state ("06" for Connecticut).
    extra_zips: ZIPs with another state's prefix that reach into this one (Census ZCTAs);
    other_zips: ZIPs with this state's prefix that lie wholly in another state."""

    def __init__(self, code, name, rate, folder, zip_prefixes, source, extra_zips=(), other_zips=(),
                 rate_changes=(), local_tax=None, meals_tax=None, reduced_rate=None, single_article=None,
                 statewide_local=None):
        self.STATE = code
        self.NAME = name
        self.TAXABILITY_FILE = Path(folder) / "taxability.csv"
        self.rates = sorted([(date.min, Decimal(rate))] +
                            [(date.fromisoformat(day), Decimal(r)) for day, r in rate_changes])
        self.today = date.today      # tests replace it to check a rate change
        self.local_tax = local_tax
        self.meals_tax = meals_tax
        self.reduced_rate = None if reduced_rate is None else Decimal(reduced_rate)
        self.single_article = single_article
        self.statewide_local = None if statewide_local is None else (Decimal(statewide_local[0]), statewide_local[1])
        self.source = source
        self.zip_prefixes = tuple(zip_prefixes)
        self.extra_zips = frozenset(extra_zips)
        self.other_zips = frozenset(other_zips)

    @property
    def rate(self):
        """The general rate in effect today."""
        today = self.today()
        return [r for day, r in self.rates if day <= today][-1]

    def has_zip(self, zip5):
        if zip5 in self.other_zips:
            return False
        return zip5 in self.extra_zips or zip5.startswith(self.zip_prefixes)

    def address_resolver(self, use_web_lookup=False):     # noqa: ARG002  (nothing to look up)
        return FlatResolver(self)

    def __repr__(self):
        return f"FlatState({self.STATE!r}, {self.NAME!r})"


class FlatResolver:
    """The state rate for any address in the state; None (an unknown ZIP) for one outside it."""

    strict = True       # the rate comes only from the state's law

    def __init__(self, state):
        self.state = state
        self.single_article = state.single_article

    def resolve(self, address):
        zip5 = split_zip(address.zip_code)[0]
        if not self.state.has_zip(zip5):
            return None
        rate = self.state.rate
        row = RateRow(
            state=self.state.STATE,
            zip_code=zip5,
            region=self.state.NAME,
            combined=rate,
            state_rate=rate,
            county_rate=Decimal(0),
            city_rate=Decimal(0),
            special_rate=Decimal(0),
            source="state-rate",
            version=f"{self.state.STATE.lower()}-law",      # set in statute, not a rate file
            layered=True,
        )
        if self.state.statewide_local is not None:
            local_rate, local_name = self.state.statewide_local
            row = replace(row, combined=rate + local_rate, special_rate=local_rate,
                          jurisdictions=(("special", local_name),))
        local = self.state.local_tax
        if self.state.reduced_rate is not None:
            state_part = self.state.reduced_rate
            reduced = replace(row, combined=state_part, state_rate=state_part)
            if local is not None:
                reduced = self._with_local(reduced, local, zip5, address.city, reduced=True)
        if local is not None:
            row = self._with_local(row, local, zip5, address.city)
        if self.state.reduced_rate is not None:
            row = replace(row, reduced=reduced)
        meals = self.state.meals_tax
        if meals is None:
            return row
        # Meals (the "meals" rule) also pay the town's meals tax.
        return replace(row, meals=self._with_local(row, meals, zip5, address.city))

    def _with_local(self, row, local, zip5, city, reduced=False):
        """row plus the local tax of the place the address is in, on the tax's layer."""
        town = local.town_for(zip5, city)
        rate = local.rate_for(town, zip5, reduced)
        region = f"{town}, {self.state.NAME}" if town else self.state.NAME
        return replace(row, region=region, combined=row.combined + rate, **{f"{local.level}_rate": rate},
                       jurisdictions=row.jurisdictions + ((local.level, local.jurisdiction(town)),))
