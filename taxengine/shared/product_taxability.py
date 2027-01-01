"""Which product categories are taxed in each state.

Each state keeps its rules in its own folder, taxengine/states/<state>/taxability.csv,
one row per category, each with the official source it came from. This module
only reads them; it knows nothing about any one state.

Every category name comes from an official source, recorded in the basis and
ref columns (see docs/product-categories.md):

    sst        the Streamlined Sales Tax Library of Definitions; ref is its number
    stripe     a Stripe product tax code, for what SST doesn't define; ref is the txcd_ code
    state_law  a state's own law, for what neither defines; ref is the statute
"""

import csv
import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

GENERAL = "general"
NONTAXABLE = "nontaxable"
SHIPPING = "delivery_charges"
BASES = ("sst", "stripe", "state_law")
KINDS = ("meals", "drugs")     # products with a rate of their own at each place (RateRow.meals, .drugs)
BY_PLACE = "by place"       # each city or borough decides (RateRow.categories: Alaska)
TAXABLE_VALUES = ("yes", "no", "reduced", "proportional", "majority", "with taxed goods", BY_PLACE) + KINDS
EXEMPT_UP_TO = re.compile(r"above (\d+(?:\.\d+)?)")   # "above 250": only the part of each item's price over $250
AT_RATE = re.compile(r"at (\d+(?:\.\d+)?)%(?: over (\d+(?:\.\d+)?))?")
# "at 7.35%": taxed at a rate of its own; "at 7.75% over 1000": the whole price of an item
# over $1,000 is taxed at 7.75%, and an item at or under $1,000 at the general rate
TAXED_SHARE = re.compile(r"on (\d+(?:\.\d+)?)%")
# "on 80%": taxed at the full rate on 80% of the price (information services in Texas,
# which exempts 20% of their price)
REDUCED_UNDER = re.compile(r"reduced under (\d+(?:\.\d+)?)")
# "reduced under 110": an item priced under $110 is taxed at the reduced rate, and one at
# or over $110 at the general rate (clothing in New York)

def canonical_category(category):
    """' Candy ' -> 'candy'; empty -> 'general'."""
    return (category or GENERAL).strip().lower()


class UnknownCategoryError(LookupError):
    """The product category has no rule for this state."""


@dataclass(frozen=True)
class Rule:
    category: str
    taxable: str        # "yes", "no", "reduced" (the state's lower rate, e.g. for groceries),
                        # "meals" (the state rate plus the town's meals tax, e.g. Massachusetts),
                        # "drugs" (the place's rate for drugs and medical appliances, Illinois),
                        # "above <amount>" (only the part of each item's price over amount, e.g.
                        # clothing in Rhode Island), "at <percent>%" (a rate of its own, e.g.
                        # meals in Connecticut), "at <percent>% over <amount>" (that rate on the
                        # whole price of an item over amount, e.g. luxury goods in Connecticut), or for delivery charges "proportional"
                        # (taxed in the share of taxed goods), "majority" (taxed in full or
                        # not at all, as most of the goods are: Illinois) or "with taxed goods"
                        # (taxed in full when any of the goods are: New York), or "reduced under
                        # <amount>" (the reduced rate for an item priced under amount, e.g.
                        # clothing under $110 in New York), or "on <percent>%" (the full rate on
                        # that share of the price, e.g. information services on 80% in Texas),
                        # or "by place" (taxed as the city or borough the address is in
                        # decides: Alaska, where each sets its own exemptions)
    description: str
    source: str
    basis: str = ""     # where the category is defined: sst, stripe or state_law
    ref: str = ""       # its id there: SST number, Stripe tax code, or statute

    @property
    def exempt_up_to(self):
        """For an "above <amount>" rule, the per-item amount that is exempt (a Decimal); else None."""
        m = EXEMPT_UP_TO.fullmatch(self.taxable)
        return Decimal(m.group(1)) if m else None

    @property
    def taxed_share(self):
        """For an "on <percent>%" rule, the share of the price taxed (Decimal("0.8")); else None."""
        m = TAXED_SHARE.fullmatch(self.taxable)
        return Decimal(m.group(1)) / 100 if m else None

    @property
    def reduced_under(self):
        """For a "reduced under <amount>" rule, the per-item price (a Decimal); else None."""
        m = REDUCED_UNDER.fullmatch(self.taxable)
        return Decimal(m.group(1)) if m else None

    @property
    def rate(self):
        """For an "at <percent>%" rule, the rate as a fraction (Decimal("0.0735")); else None."""
        m = AT_RATE.fullmatch(self.taxable)
        return Decimal(m.group(1)) / 100 if m else None

    @property
    def rate_over(self):
        """For an "at <percent>% over <amount>" rule, the per-item price the rate applies above
        (a Decimal); else None."""
        m = AT_RATE.fullmatch(self.taxable)
        return Decimal(m.group(2)) if m and m.group(2) else None


# States without a file: general goods and delivery charges are taxed in full.
DEFAULT_RULES = {
    GENERAL: Rule(GENERAL, "yes", "Physical goods", "", "stripe", "txcd_99999999"),
    NONTAXABLE: Rule(NONTAXABLE, "no", "Marked as not subject to sales tax", "", "stripe", "txcd_00000000"),
    SHIPPING: Rule(SHIPPING, "yes", "Delivery charges", "", "sst", "11010"),
}


def load_taxability(files):
    """Read {state: path to its taxability.csv} into {state: {category: Rule}}."""
    rules = {}
    for state, path in sorted(files.items()):
        path = Path(path)
        with open(path, newline="", encoding="utf-8") as f:
            state_rules = {}
            for rec in csv.DictReader(f):
                taxable = rec["taxable"].strip().lower()
                if taxable not in TAXABLE_VALUES and not (EXEMPT_UP_TO.fullmatch(taxable)
                                                          or AT_RATE.fullmatch(taxable)
                                                          or REDUCED_UNDER.fullmatch(taxable)
                                                          or TAXED_SHARE.fullmatch(taxable)):
                    raise ValueError(f"{path}: taxable must be one of {', '.join(TAXABLE_VALUES)}, "
                                     f"'above <amount>', 'at <percent>%', 'at <percent>% over <amount>' "
                                     f"'reduced under <amount>' or 'on <percent>%', not {taxable!r}")
                basis = rec["basis"].strip()
                if basis not in BASES:
                    raise ValueError(f"{path}: basis must be one of {', '.join(BASES)}, not {basis!r}")
                rule = Rule(rec["category"].strip(), taxable, rec["description"], rec["source"],
                            basis, rec["ref"].strip())
                state_rules[rule.category] = rule
        rules[state.upper()] = state_rules
    return rules


def rule_for(rules, state, category):
    state_rules = rules.get(state.upper(), DEFAULT_RULES)
    category = canonical_category(category)
    if category not in state_rules:
        known = ", ".join(sorted(state_rules))
        raise UnknownCategoryError(f"No {state.upper()} rule for category {category!r}; known: {known}")
    return state_rules[category]
