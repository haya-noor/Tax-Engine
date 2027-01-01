"""The tax calculator: rate lookup by ZIP code and the tax for an amount.

Given a US ZIP code and an amount, return the state, county, city and
special-district rates, the combined rate, and the tax.

Rates come from each state's own source where it has one (Washington: the
Department of Revenue, see taxengine/states/washington/), otherwise from the
ZIP5 rate tables in data/ (one CSV per state).
No platform code lives here. Checkout or billing systems connect through
adapters outside this package that call TaxEngine.calculate().
"""

import csv
import os
from dataclasses import dataclass, replace
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from .product_taxability import load_taxability

CENT = Decimal("0.01")

# Optional ZIP5 rate tables (TAXRATES_ZIP5_*.csv) for states with no official source
# of their own yet: <repo>/data/zip5, or set TAXENGINE_RATES_DIR. Washington doesn't
# use them (its rates come from taxengine/states/washington/), so the folder may be
# absent.
DEFAULT_RATES_DIR = Path(
    os.environ.get(
        "TAXENGINE_RATES_DIR",
        Path(__file__).resolve().parents[2] / "data" / "zip5",
    )
)


@dataclass(frozen=True)
class SingleArticleCap:
    """A single article rule: local taxes apply only to the first local_cap of each
    article's price, and a state single article tax of band_rate applies to the part
    between local_cap and band_top (Tennessee; Florida's surtax has only the cap, so
    band_top is local_cap). uncapped: product categories taxed in full by local rates
    (e.g. digital products and services)."""
    local_cap: Decimal
    band_top: Decimal
    band_rate: Decimal
    uncapped: frozenset = frozenset()


@dataclass(frozen=True)
class TaxCap:
    """A local tax charged on only the first part of a sale (Alaska's tax caps, see the
    commission's Tax Cap Guidance): layer and jurisdiction name the tax; item is the taxed
    part of each item's price, service of each service's, and transaction of the whole
    sale (one invoice). None where the jurisdiction has no such cap."""
    layer: str
    jurisdiction: str
    item: object = None             # Decimal or None
    service: object = None
    transaction: object = None


class NoReducedRateError(LookupError):
    """A product rule asks for the reduced rate, but the rate source has none."""


class NoKindRateError(LookupError):
    """A meals or drugs rate was asked for where the rate source has none."""


class LocalTaxError(ValueError):
    """A category's own rate was asked for at an address with local taxes, which it can't replace."""


class UnknownZipError(LookupError):
    """The ZIP code is not in the rate tables."""


class AmbiguousZipError(LookupError):
    """The ZIP code exists in more than one state; pass state= to choose."""


@dataclass(frozen=True)
class RateRow:
    state: str
    zip_code: str
    region: str
    combined: Decimal
    state_rate: Decimal
    county_rate: Decimal
    city_rate: Decimal
    special_rate: Decimal
    # Where the rate came from: "zip5" for the ZIP5 tables, or an address source
    # such as "dor-address". Address sources give one combined local rate.
    source: str = "zip5"
    # The rate files used, e.g. "dor-20261001"; empty means the engine's ZIP5 tables.
    version: str = ""
    # True when state/county/city/special are a real breakdown (ZIP5 tables, SST
    # boundary files). False: the source gives one local rate (state + "local" layers).
    layered: bool = False
    # Optional (layer, jurisdiction name) pairs, e.g. (("county", "Franklin County"),).
    jurisdictions: tuple = ()
    # The same place's reduced rates (e.g. Georgia taxes groceries at the local rate
    # only), as a RateRow; None where the source has no reduced rate.
    reduced: object = None
    # The same place's rate for restaurant meals, where towns add a meals tax
    # (Massachusetts), as a RateRow; None where the source has none.
    meals: object = None
    # The same place's rate for drugs and medical appliances, where they have a rate of
    # their own with local taxes on it (Illinois), as a RateRow; None where the source has none.
    drugs: object = None
    # The same place's rates for product categories its jurisdictions tax in their own way
    # (a product rule of "by place": Alaska's cities and boroughs), as (category, RateRow)
    # pairs; a category left out has the place's general rates.
    categories: tuple = ()
    # TaxCaps on the place's local taxes (Alaska), each on one of the row's layers.
    caps: tuple = ()


@dataclass(frozen=True)
class Address:
    """A street address. zip_code may be 5 or 9 digits ("98004" or "98004-1234")."""
    line1: str
    city: str
    state: str
    zip_code: str


@dataclass(frozen=True)
class LayerTax:
    layer: str      # "state", "county", "city", "special", or "local" (county + city + district together)
    rate: Decimal
    tax: Decimal
    jurisdiction: str = ""      # the body that levies it, e.g. "Franklin County", when the source names it
    taxable: object = None      # the amount this layer taxes, when it isn't the whole amount (Decimal)
    single_article: bool = False    # Tennessee's state single article tax (see SingleArticleCap)


@dataclass(frozen=True)
class TaxResult:
    zip_code: str
    state: str
    region: str
    amount: Decimal
    combined_rate: Decimal
    total_tax: Decimal
    layers: list
    rate_version: str = ""    # the rate files used, e.g. "dor-20261001"
    source: str = "zip5"      # "zip5", or the address source used, e.g. "dor-address"

    def balanced_layers(self):
        """The layers with a rate, adjusted so their taxes add up to total_tax.

        Each layer is rounded on its own, so they can miss the total by a cent.
        Systems that sum the layers (e.g. an invoice showing one tax line per
        layer) need them to match, so the difference goes on the largest layer.
        """
        layers = [l for l in self.layers if l.rate]
        if not layers:
            return []
        diff = self.total_tax - sum(l.tax for l in layers)
        if diff:
            i = max(range(len(layers)), key=lambda i: layers[i].rate)
            big = layers[i]
            layers[i] = replace(big, tax=big.tax + diff)
        return layers

    def __str__(self):
        lines = [
            f"ZIP {self.zip_code}  {self.region}, {self.state}"
            + (f"  (rate by {self.source})" if self.source != "zip5" else ""),
            f"Amount:        {self.amount:>10}",
        ]
        for layer in self.layers:
            lines.append(f"  {layer.layer:<8} {pct(layer.rate):>9}  {layer.tax:>10}")
        lines.append(f"Combined rate: {pct(self.combined_rate):>9}")
        lines.append(f"Total tax:     {self.total_tax:>10}")
        lines.append(f"Grand total:   {self.amount + self.total_tax:>10}")
        return "\n".join(lines)


def pct(rate):
    """Decimal('0.1055') or '0.1055' -> '10.55%'."""
    return f"{(Decimal(rate) * 100).normalize():f}%"


def money(value):
    """Round to cents, half up (the usual US sales tax rounding)."""
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def normalize_zip(zip_code):
    """Accept '02108', '02108-1234', ' 2108 ' or 2108 and return '02108'."""
    text = str(zip_code).strip().split("-")[0]
    if not text.isdigit() or len(text) > 5:
        raise ValueError(f"Not a valid US ZIP code: {zip_code!r}")
    return text.zfill(5)


def split_zip(zip_code):
    """'98004-1234' or '980041234' -> ('98004', '1234'); '98004' -> ('98004', None)."""
    digits = "".join(c for c in str(zip_code) if c.isdigit())
    if len(digits) == 9:
        return digits[:5], digits[5:]
    return normalize_zip(zip_code), None


def parse_states(text):
    """'WA, oh' -> ['WA', 'OH']; empty -> None (every state)."""
    states = [s.strip().upper() for s in (text or "").split(",") if s.strip()]
    return states or None


def load_rates(rates_dir, states=None):
    """Read TAXRATES_ZIP5_*.csv files into {zip: [RateRow, ...]}.

    A list, because about 80 ZIPs cross a state line (e.g. 88240 is in NM and TX).
    With states (e.g. {"IL"}), only those states' files are read.
    """
    rates = {}
    if rates_dir == DEFAULT_RATES_DIR and not Path(rates_dir).is_dir():
        return rates     # no shared tables installed: only states with their own source
    files = sorted(Path(rates_dir).glob("TAXRATES_ZIP5_*.csv"))
    if states:
        # File names look like TAXRATES_ZIP5_CA202610.csv: the state follows "ZIP5_".
        files = [f for f in files if f.name[len("TAXRATES_ZIP5_"):][:2] in states]
    if not files:
        raise FileNotFoundError(f"No TAXRATES_ZIP5_*.csv files in {rates_dir}")
    for path in files:
        with open(path, newline="", encoding="utf-8") as f:
            for rec in csv.DictReader(f):
                row = RateRow(
                    state=rec["State"],
                    zip_code=rec["ZipCode"].zfill(5),
                    region=rec["TaxRegionName"],
                    combined=Decimal(rec["EstimatedCombinedRate"]),
                    state_rate=Decimal(rec["StateRate"]),
                    county_rate=Decimal(rec["EstimatedCountyRate"]),
                    city_rate=Decimal(rec["EstimatedCityRate"]),
                    special_rate=Decimal(rec["EstimatedSpecialRate"]),
                )
                rates.setdefault(row.zip_code, []).append(row)
    return rates


class TaxEngine:
    """Calculates tax for the states we collect in.

    collect_in: the states the seller is registered in, e.g. {"WA"}. Addresses in
    any other state get 0 tax. None means every state in the rate tables.
    taxability_files: {state: rules CSV}; default = each state folder's
    taxability.csv (see taxengine/states/ and product_taxability.py).
    resolvers: optional {state: resolver} for rates by street address. A resolver
    has resolve(Address) -> RateRow or None; None falls back to the ZIP5 tables.
    taxengine.states.address_resolvers() gives one per state that has one.
    """

    def __init__(self, rates_dir=DEFAULT_RATES_DIR, collect_in=None, taxability_files=None,
                 resolvers=None):
        self.resolvers = {k.upper(): v for k, v in (resolvers or {}).items()}
        self.collect_in = {s.upper() for s in collect_in} if collect_in else None
        self.rates = load_rates(rates_dir, self.collect_in)
        self.rate_version = Path(rates_dir).name if self.rates else ""
        if taxability_files is None:
            from ..states import taxability_files as state_files   # states build on shared, not the other way
            taxability_files = state_files()
        self.taxability = load_taxability(taxability_files)

    def collects_in(self, state):
        return self.collect_in is None or state.upper() in self.collect_in

    def find_rate(self, zip_code, state=None):
        zip_code = normalize_zip(zip_code)
        rows = self.rates.get(zip_code)
        if not rows:
            raise UnknownZipError(f"ZIP {zip_code} is not in the rate tables")
        if state:
            rows = [r for r in rows if r.state == state.upper()]
            if not rows:
                raise UnknownZipError(f"ZIP {zip_code} is not in {state.upper()}")
        if len(rows) > 1:
            states = ", ".join(r.state for r in rows)
            raise AmbiguousZipError(f"ZIP {zip_code} is in {states}; pass state=")
        return rows[0]

    def rate_for(self, zip_code, state=None, address=None):
        """The rate row for an address: by street address when a resolver for its
        state gives one, otherwise by ZIP5."""
        if address is None and state and state.upper() in self.resolvers:
            address = Address("", "", state.upper(), str(zip_code))     # ZIP only: the state's own files
        if address is not None:
            resolver = self.resolvers.get((state or address.state or "").upper())
            if resolver:
                row = resolver.resolve(address)
                if row is not None:
                    return row
                if getattr(resolver, "strict", False):
                    # This state's rates come only from its own official source.
                    raise UnknownZipError(f"{address.state.upper() or state} has no official rate for ZIP "
                                          f"{normalize_zip(zip_code)}")
        return self.find_rate(zip_code, state)

    def _single_article(self, row, amount, layers, cap, articles):
        layers = _capped_layers(amount, layers, cap, articles)
        return TaxResult(
            zip_code=row.zip_code, state=row.state, region=row.region, amount=amount,
            combined_rate=row.combined, total_tax=sum((l.tax for l in layers), money(0)), layers=layers,
            rate_version=row.version or self.rate_version, source=row.source)

    def single_article(self, state):
        """The state's SingleArticleCap (Tennessee, Florida), or None."""
        return getattr(self.resolvers.get((state or "").upper()), "single_article", None)

    def is_service(self, state, category):
        """Whether a category is a service where local taxes cap each service on its own
        (the state resolver's services: Alaska's digital services)."""
        return category in getattr(self.resolvers.get((state or "").upper()), "services", ())

    def calculate(self, zip_code, amount, state=None, address=None, reduced=False, articles=None, rate=None,
                  kind=None, category=None, service=False, allowance=None):
        """Tax on amount. Pass address (an Address) to use the street address where
        a resolver for that state is set up. reduced: use the place's reduced rate
        (a product rule of "reduced", e.g. groceries in Georgia). articles: how many
        single articles amount is for, in a state with a single article rule (Tennessee);
        None taxes the whole amount at every rate. rate: a state rate of the product's
        own in place of the general one (a product rule of "at 7.35%", e.g. meals in
        Connecticut), for states with no local taxes. kind: "meals" or "drugs", to use the
        place's own rate for that kind of product (a product rule of "meals" or "drugs":
        the state rate plus the town's meals tax in Massachusetts, Illinois's drug rate).
        category: the product category, for a product rule of "by place" (the place's own
        rates for it, RateRow.categories). Where the place caps its tax (RateRow.caps),
        articles counts the items for a cap per item, service says amount is for services
        (a cap per service), and allowance is {jurisdiction: untaxed part of its cap per
        sale}, shared by the lines of one sale and used up by each (None: amount is the whole sale)."""
        amount = money(amount)
        if state and not self.collects_in(state):
            return untaxed(normalize_zip(zip_code), state.upper(), amount, self.rate_version)
        row = self.rate_for(zip_code, state, address)
        if rate is not None:
            if row.combined != row.state_rate:
                raise LocalTaxError(f"{row.state} ZIP {row.zip_code} has local taxes: a product rate of its "
                                    f"own can't replace them")
            row = replace(row, combined=rate, state_rate=rate)
        if kind:
            if getattr(row, kind) is None:
                raise NoKindRateError(f"{row.state} has no {kind} rate for ZIP {row.zip_code} in its rate source")
            row = getattr(row, kind)
        if reduced:
            if row.reduced is None:
                raise NoReducedRateError(f"{row.state} has no reduced rate for ZIP {row.zip_code} in its rate source")
            row = row.reduced
        if category:
            row = dict(row.categories).get(category, row)
        if row.source == "zip5" or row.layered:
            names = dict(row.jurisdictions)
            layers = [
                LayerTax(layer, rate, money(amount * rate), names.get(layer, ""))
                for layer, rate in (("state", row.state_rate), ("county", row.county_rate),
                                    ("city", row.city_rate), ("special", row.special_rate))
            ]
            cap = self.single_article(row.state) if articles else None
            if cap:
                return self._single_article(row, amount, layers, cap, articles)
            if row.caps:
                layers = _tax_capped(amount, layers, row.caps, articles or 1, service, allowance)
                return TaxResult(
                    zip_code=row.zip_code, state=row.state, region=row.region, amount=amount,
                    combined_rate=row.combined, total_tax=sum((l.tax for l in layers), money(0)), layers=layers,
                    rate_version=row.version or self.rate_version, source=row.source)
        else:
            local = row.combined - row.state_rate
            layers = [
                LayerTax("state", row.state_rate, money(amount * row.state_rate)),
                LayerTax("local", local, money(amount * local)),
            ]
        # The total uses the combined rate, so it is never off by a rounded cent
        # from summing the layers. The layers are the breakdown for display.
        return TaxResult(
            zip_code=row.zip_code,
            state=row.state,
            region=row.region,
            amount=amount,
            combined_rate=row.combined,
            total_tax=money(amount * row.combined),
            layers=layers,
            rate_version=row.version or self.rate_version,
            source=row.source,
        )


def _capped_layers(amount, layers, cap, articles):
    """Layers under a single article rule: the state rate on the whole amount, local rates
    on the first cap.local_cap of each article, and the state single article tax."""
    per_article = amount / articles
    local_base = money(min(per_article, cap.local_cap) * articles)
    band = money(max(Decimal(0), min(per_article, cap.band_top) - cap.local_cap) * articles)
    out = [l if l.layer == "state" or local_base == amount else
           LayerTax(l.layer, l.rate, money(local_base * l.rate), l.jurisdiction, local_base) for l in layers]
    if band and cap.band_rate:
        out.append(LayerTax("state", cap.band_rate, money(band * cap.band_rate), "", band, single_article=True))
    return out


def _tax_capped(amount, layers, caps, articles, service, allowance):
    """Layers where local taxes are capped: a capped layer taxes only the first cap.item (or
    cap.service) of each item's price, and of what is left, no more than the rest of its
    cap per sale (allowance, which this sale's lines use up in turn)."""
    allowance = {} if allowance is None else allowance      # None: amount is the whole sale
    by_layer = {cap.layer: cap for cap in caps}
    out = []
    for l in layers:
        cap = by_layer.get(l.layer)
        if cap is None or not l.rate:
            out.append(l)
            continue
        base = amount
        per_item = cap.service if service else cap.item
        if per_item is not None:
            base = money(min(amount / articles, per_item) * articles)
        if cap.transaction is not None:
            left = allowance.setdefault(cap.jurisdiction, cap.transaction)
            base = min(base, left)
            allowance[cap.jurisdiction] = left - base
        out.append(l if base == amount else LayerTax(l.layer, l.rate, money(base * l.rate), l.jurisdiction, base))
    return out


def untaxed(zip_code, state, amount, rate_version="", reason="not collected in this state"):
    """A zero-tax result: a state we don't collect in, or an exempt product."""
    return TaxResult(
        zip_code=zip_code,
        state=state,
        region=reason,
        amount=amount,
        combined_rate=Decimal("0"),
        total_tax=money(0),
        layers=[],
        rate_version=rate_version,
    )
