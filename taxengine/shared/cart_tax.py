"""Tax for a whole cart: several lines, quantities, discounts, categories and shipping.

Each line is taxed on its own and rounded to the cent (per-line rounding), so
the cart total is the sum of the lines. A local tax capped per sale (Alaska) is used up
by the lines in order, then shipping. Product categories decide whether a
line is taxed (see product_taxability.py); shipping follows the state's shipping rule.
"""

from dataclasses import dataclass
from decimal import Decimal

from .tax_calculator import money, normalize_zip, untaxed
from .product_taxability import BY_PLACE, GENERAL, KINDS, SHIPPING, rule_for


@dataclass(frozen=True)
class CartLine:
    id: str
    unit_price: Decimal
    quantity: int = 1
    discount: Decimal = Decimal("0")     # total discount on the line, not per unit
    category: str = GENERAL
    articles: int = 0       # single articles on the line, if not quantity (see SingleArticleCap)

    @property
    def net(self):
        return money(Decimal(str(self.unit_price)) * self.quantity - Decimal(str(self.discount)))


@dataclass(frozen=True)
class LineTax:
    line_id: str
    category: str
    taxable: bool
    tax: object          # TaxResult; its .amount is the taxed amount


@dataclass(frozen=True)
class CartResult:
    state: str
    zip_code: str
    lines: list          # LineTax per cart line
    shipping: object     # LineTax for shipping, or None
    subtotal: Decimal    # lines after discounts, plus shipping
    total_tax: Decimal

    @property
    def total(self):
        return self.subtotal + self.total_tax

    def __str__(self):
        out = [f"Cart for ZIP {self.zip_code}, {self.state}"]
        for t in self.lines + ([self.shipping] if self.shipping else []):
            label = "taxed" if t.taxable else "exempt"
            out.append(f"  {t.line_id:<20} {t.category:<20} {label:<7} {t.tax.total_tax:>8}")
        out.append(f"Subtotal:   {self.subtotal:>10}")
        out.append(f"Total tax:  {self.total_tax:>10}")
        out.append(f"Total:      {self.total:>10}")
        return "\n".join(out)


def calculate_cart(engine, zip_code, state, lines, shipping=0, address=None):
    """Tax every line of a cart, plus shipping, for one shipping address.

    address: optional Address, for rates by street address (see TaxEngine).
    """
    state = state.upper()
    zip_code = normalize_zip(zip_code)
    allowance = {}      # the untaxed part of each local tax cap per sale, used up line by line (Alaska)
    results = [_tax_line(engine, zip_code, state, line.id, line.net, line.category, address,
                         line.articles or line.quantity, allowance) for line in lines]

    shipping_tax = None
    shipping = money(shipping)
    if shipping:
        prices = [line.net for line in lines]       # shipping follows the goods by price, not taxed amount
        shipping_tax = _tax_shipping(engine, zip_code, state, shipping, list(zip(prices, results)), address,
                                     allowance)

    all_taxes = results + ([shipping_tax] if shipping_tax else [])
    return CartResult(
        state=state,
        zip_code=zip_code,
        lines=results,
        shipping=shipping_tax,
        subtotal=sum((line.net for line in lines), money(0)) + shipping,
        total_tax=sum((t.tax.total_tax for t in all_taxes), money(0)),
    )


def _tax_line(engine, zip_code, state, line_id, amount, category, address=None, articles=None, allowance=None):
    rule = rule_for(engine.taxability, state, category)
    if rule.taxable == BY_PLACE:
        # The place's own rates for the category; each city and borough may exempt it.
        tax = engine.calculate(zip_code, amount, state=state, address=address, category=rule.category,
                               articles=articles, service=engine.is_service(state, rule.category),
                               allowance=allowance)
        if not tax.total_tax and not tax.combined_rate:
            reason = f"exempt: {rule.category} in {tax.region}"
            return LineTax(line_id, rule.category, False, untaxed(zip_code, state, amount, engine.rate_version, reason))
        return LineTax(line_id, rule.category, True, tax)
    threshold = rule.exempt_up_to
    if threshold is not None:
        # Only the part of each item's price over the threshold is taxed (Rhode Island clothing).
        items = articles or 1
        taxed_part = money(max(amount / items - threshold, Decimal(0)) * items)
        if not taxed_part:
            reason = f"exempt: {rule.category} up to ${threshold} an item"
            return LineTax(line_id, rule.category, False, untaxed(zip_code, state, amount, engine.rate_version, reason))
        return LineTax(line_id, rule.category, True, engine.calculate(zip_code, taxed_part, state=state, address=address))
    if rule.taxed_share is not None:
        # The full rate on a share of the price (Texas taxes information services on 80%).
        return LineTax(line_id, rule.category, True,
                       engine.calculate(zip_code, money(amount * rule.taxed_share), state=state, address=address))
    if rule.rate is not None and (rule.rate_over is None or amount / (articles or 1) > rule.rate_over):
        # A rate of the category's own (meals in Connecticut), or for an item over a price
        # (luxury goods in Connecticut: the whole price, not only the part over it).
        return LineTax(line_id, rule.category, True,
                       engine.calculate(zip_code, amount, state=state, address=address, rate=rule.rate))
    if rule.taxable in ("yes", "reduced") + KINDS or rule.rate_over is not None or rule.reduced_under is not None:
        # "reduced under 110": the reduced rate for an item priced under $110 (New York clothing)
        reduced = rule.taxable == "reduced" or (rule.reduced_under is not None
                                                and amount / (articles or 1) < rule.reduced_under)
        cap = engine.single_article(state)
        if cap and rule.category in cap.uncapped:
            articles = None         # local rates on the whole amount (shipping, services, digital goods)
        tax = engine.calculate(zip_code, amount, state=state, address=address, reduced=reduced,
                               kind=rule.taxable if rule.taxable in KINDS else None,
                               articles=articles, service=engine.is_service(state, rule.category),
                               allowance=allowance)
        return LineTax(line_id, rule.category, True, tax)
    reason = f"exempt: {rule.category}"
    return LineTax(line_id, rule.category, False, untaxed(zip_code, state, amount, engine.rate_version, reason))


def _tax_shipping(engine, zip_code, state, shipping, results, address, allowance=None):
    """results: (price, LineTax) for each line."""
    rule = rule_for(engine.taxability, state, SHIPPING)
    if rule.taxable == "majority":
        return _tax_shipping_by_majority(engine, zip_code, state, shipping, results, address)
    if rule.taxable == "with taxed goods" and not any(t.taxable and t.tax.combined_rate for _, t in results):
        # Taxed in full with any taxed goods, as one charge on the bill (New York, TB-ST-838);
        # goods at a rate of 0 (clothing under $110 in New York City) count as exempt
        reason = "exempt: shipping for exempt goods"
        return LineTax(SHIPPING, SHIPPING, False, untaxed(zip_code, state, shipping, engine.rate_version, reason))
    if rule.taxable == "with taxed goods":
        return LineTax(SHIPPING, SHIPPING, True, engine.calculate(zip_code, shipping, state=state, address=address,
                                                                  allowance=allowance))
    if rule.taxable != "proportional":
        return _tax_line(engine, zip_code, state, SHIPPING, shipping, SHIPPING, address, allowance=allowance)
    # Taxed in the same share as the goods, by price, at the full rate (goods at a
    # reduced rate count as taxed, so shipping is never under-taxed).
    goods = sum((price for price, _ in results), money(0))
    taxable_goods = sum((price for price, t in results if t.taxable), money(0))
    share = taxable_goods / goods if goods > 0 else Decimal(0)
    taxable_part = money(shipping * share)
    if not taxable_part:
        reason = "exempt: shipping for exempt goods"
        return LineTax(SHIPPING, SHIPPING, False, untaxed(zip_code, state, shipping, engine.rate_version, reason))
    return LineTax(SHIPPING, SHIPPING, True, engine.calculate(zip_code, taxable_part, state=state, address=address,
                                                              allowance=allowance))


def _tax_shipping_by_majority(engine, zip_code, state, shipping, results, address):
    """Shipping follows most of the goods, by price (Illinois, 86 Ill. Adm. Code 130.415):
    exempt when the exempt goods cost more than the taxed ones, else taxed in full at the
    rate of the goods that cost the most (the general rate unless goods at another rate,
    such as groceries, cost more than those at the general rate)."""
    by_rule = {}
    for price, t in results:
        taxable = rule_for(engine.taxability, state, t.category).taxable if t.taxable else "no"
        by_rule[taxable] = by_rule.get(taxable, money(0)) + price
    exempt = by_rule.pop("no", money(0))
    if not by_rule or exempt > sum(by_rule.values()):
        reason = "exempt: shipping for mostly exempt goods"
        return LineTax(SHIPPING, SHIPPING, False, untaxed(zip_code, state, shipping, engine.rate_version, reason))
    general = by_rule.get("yes", money(0))
    taxable, total = max(by_rule.items(), key=lambda item: item[1])
    if total <= general:
        taxable = "yes"
    tax = engine.calculate(zip_code, shipping, state=state, address=address, reduced=taxable == "reduced",
                           kind=taxable if taxable in KINDS else None)
    return LineTax(SHIPPING, SHIPPING, True, tax)

