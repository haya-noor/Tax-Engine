"""Alaska's local sales taxes, by the members of the Alaska Remote Seller Sales Tax
Commission that tax an address (the files update_rates.py writes).

A member is a borough (the county layer) or a city (the city layer); an address in a city
inside a taxing borough pays both (Homer and the Kenai Peninsula Borough). The members come
from the commission's own tax lookup for a street address, when it is on, the way the
commission's Code lets sellers use its address database (section 250); otherwise from the
ZIP code and city, by the commission's ZIP rate sheet. A ZIP and city it lists both inside
and outside city limits get the higher rate, so the tax is never under-collected by
guessing. An Alaska ZIP the sheet doesn't list has no member tax.
"""

import csv
import json
import logging
import re
import urllib.request
from collections import defaultdict
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from ...shared.rate_files import USER_AGENT
from ...shared.tax_calculator import RateRow, TaxCap, split_zip

log = logging.getLogger(__name__)
ZIP_PREFIXES = ("995", "996", "997", "998", "999")


def _city(name):
    """How an address's city would match the ZIP sheet's: "St. Paul" and "SAINT PAUL" -> "ST PAUL"."""
    name = re.sub(r"[^A-Z ]", " ", name.upper()).replace("SAINT ", "ST ")
    return re.sub(r"\s+", " ", name).strip()


def _in_season(months, day):
    """Whether day is in a season of months "4-9" (April to September) or "11-4"; always for ""."""
    if not months:
        return True
    first, last = (int(m) for m in months.split("-"))
    return first <= day.month <= last if first <= last else day.month >= first or day.month <= last


class PlaceRates:
    """The commission's members, rates, caps and exemptions, from the files in folder."""

    def __init__(self, folder, today=date.today):
        self.folder = Path(folder)
        self.today = today
        self.places = {}            # place -> (level, [(rate, effective, months)])
        if self.ready():
            self._load()

    def ready(self):
        return (self.folder / "places.csv").exists()

    def _read(self, name):
        with open(self.folder / name, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def _load(self):
        rows = self._read("places.csv")
        for r in rows:
            level, rates = self.places.setdefault(r["place"], (r["level"], []))
            rates.append((Decimal(r["rate"]), date.fromisoformat(r["effective"]) if r["effective"] else date.min,
                          r["months"]))
        self.version = f"arsstc-{rows[0]['sheet'].replace('-', '')}" if rows else "arsstc"
        self.caps = {r["place"]: tuple(Decimal(r[k]) if r[k] else None for k in ("item", "service", "transaction"))
                     for r in self._read("caps.csv")}
        self.exemptions = defaultdict(list)         # place -> [(category, effective)]
        for r in self._read("exemptions.csv"):
            self.exemptions[r["place"]].append((r["category"], date.fromisoformat(r["effective"])))
        self.zips = defaultdict(list)               # zip -> [(city, (place, ...))]
        for r in self._read("zip_places.csv"):
            self.zips[r["zip"]].append((_city(r["city"]), tuple(p for p in r["places"].split(";") if p)))
        self.ids = {r["id"]: r["place"] for r in self._read("place_ids.csv")}

    def rate(self, place, day):
        """The place's rate on day, or None before remote sellers start collecting it."""
        _, rates = self.places[place]
        found = [r for r, start, months in rates if start <= day and _in_season(months, day)]
        return found[0] if found else None

    def total(self, places, day):
        return sum((self.rate(p, day) or Decimal(0) for p in places), Decimal(0))

    def by_zip(self, zip5, city, day):
        """The members that tax an address, from its ZIP code and city (see the module docstring)."""
        rows = self.zips.get(zip5, [])
        matching = [places for c, places in rows if c == _city(city)] or [places for _, places in rows]
        return max(matching, key=lambda places: self.total(places, day), default=())

    def row(self, zip5, places, source, day):
        """The RateRow for an address the members in places tax."""
        taxing = [p for p in dict.fromkeys(places) if p in self.places and self.rate(p, day)]
        layers = defaultdict(Decimal)
        for p in taxing:
            layers[self.places[p][0]] += self.rate(p, day)
        caps = tuple(TaxCap(self.places[p][0], p, *self.caps[p]) for p in taxing if p in self.caps)
        row = RateRow(
            state="AK", zip_code=zip5,
            region=", ".join(sorted(taxing, key=lambda p: self.places[p][0] != "city")) or "Alaska: no local tax",
            combined=sum(layers.values(), Decimal(0)), state_rate=Decimal(0),
            county_rate=layers["county"], city_rate=layers["city"], special_rate=Decimal(0),
            source=source, version=self.version, layered=True,
            jurisdictions=tuple((self.places[p][0], p) for p in taxing), caps=caps,
        )
        exempt = defaultdict(list)                  # category -> the places that exempt it
        for p in taxing:
            for category, start in self.exemptions.get(p, []):
                if start <= day:
                    exempt[category].append(p)
        categories = []
        for category, places_exempt in sorted(exempt.items()):
            level_rates = dict(layers)
            for p in places_exempt:
                level_rates[self.places[p][0]] -= self.rate(p, day)
            categories.append((category, replace(
                row, combined=sum(level_rates.values(), Decimal(0)), county_rate=level_rates.get("county", Decimal(0)),
                city_rate=level_rates.get("city", Decimal(0)),
                caps=tuple(c for c in caps if c.jurisdiction not in places_exempt))))
        return replace(row, categories=tuple(categories))


def _post(url, body, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


class CommissionLookup:
    """The commission's tax lookup: the places (by its ids) an address is in, or None when it
    can't say. Answers are cached per address. post(url, body, timeout) -> the JSON answer;
    replace it in tests to avoid the network."""

    def __init__(self, api, post=_post, timeout=5, today=date.today):
        self.api = api
        self.post = post
        self.timeout = timeout
        self.today = today
        self.cache = {}

    def find(self, address):
        query = f"{address.line1.strip()}, {address.city.strip()}, AK {address.zip_code.strip()}"
        if query.upper() not in self.cache:
            self.cache[query.upper()] = self._ask(query)
        return self.cache[query.upper()]

    def _ask(self, query):
        try:
            answer = self.post(f"{self.api}/places.pinpoints",
                               {"queries": [query], "snapshot": self.today().isoformat()}, self.timeout)
            place = answer["places"][0]
        except (OSError, ValueError, KeyError, IndexError) as e:
            log.warning("Alaska commission lookup failed (%s); using the ZIP code", e)
            return None
        info = place.get("googleInfo") or {}
        if not (place.get("pinpoint") or {}).get("valid") or info.get("partialMatch") or not info.get("valid"):
            log.warning("Alaska commission lookup could not place %r; using the ZIP code", query)
            return None
        return [str(r["placeId"]) for r in place.get("results", [])]


class AlaskaResolver:
    """RateRows for Alaska addresses: by the commission lookup when there is one and the
    address has a street, else by ZIP code and city. None outside Alaska."""

    strict = True           # Alaska's rates come only from the commission's files
    single_article = None

    def __init__(self, rates, lookup=None, services=frozenset()):
        self.rates = rates
        self.lookup = lookup
        self.services = services

    def resolve(self, address):
        zip5 = split_zip(address.zip_code)[0]
        if not self.rates.ready() or not zip5.startswith(ZIP_PREFIXES):
            return None
        day = self.rates.today()
        ids = self.lookup.find(address) if self.lookup and address.line1.strip() else None
        if ids is not None:
            places = [self.rates.ids[i] for i in ids if i in self.rates.ids]
            return self.rates.row(zip5, places, "arsstc-address", day)
        return self.rates.row(zip5, self.rates.by_zip(zip5, address.city, day), "arsstc-zip", day)
