# District of Columbia (DC)

DC's sales tax is 6%, rising to 7% on October 1, 2027, with no local taxes on top
(D.C. Code 47-2002(a)). DC is not a Streamlined Sales Tax member, so there are no rate
files: the rate and its scheduled change are set in `__init__.py`, with the law they
come from, the same way as [connecticut/](../connecticut/README.md). The 7% rate
applies by itself from October 1, 2027.

| File | What it is |
|---|---|
| `__init__.py` | registers DC: code, name, rate and its change, and which ZIP codes are in it |
| `taxability.csv` | which product categories are taxed in DC, and at what rate |

An address is in DC when its ZIP starts with 200, 202 to 205 or 569. Any other ZIP with
`state="DC"` is refused as unknown. The result's `source` is `state-rate`.

## Product taxability: `taxability.csv`

- Groceries that SNAP can buy are exempt, and that includes candy and bottled water.
  Soft drinks are taxed at 8% (the `at 8%` rule), and restaurant meals and other food
  prepared to eat right away at 10% (`at 10%`).
- Medicine is exempt with or without a prescription, and so are vitamins and
  supplements (OTR Tax Guide for Food).
- Digital goods, software, SaaS and newspapers (printed or digital) are taxed.
- Shipping is taxed: a delivery in DC with its own charge is a taxable sale.

To check with an adviser: whether the 8% and 10% rates change when the general rate
does. The law sets no date for them, so they stay as they are here.

Not covered: alcohol sold to take away (10.25%), hotels, parking and rental cars.

These rules were researched from the D.C. Code and Office of Tax and Revenue guidance in
December 2026 and should be checked by the client or a tax adviser before going live.
