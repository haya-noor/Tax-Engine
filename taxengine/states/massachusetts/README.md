# Massachusetts (MA)

Massachusetts's sales tax is 6.25% everywhere: cities and towns have no sales tax of
their own on goods (G.L. c. 64H, s. 2). Massachusetts is not a Streamlined Sales Tax
member, so there are no rate files: the rate is set in `__init__.py`, with the law it
comes from, the same way as [connecticut/](../connecticut/README.md).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, rate, and which ZIP codes are in it |
| `taxability.csv` | which product categories are taxed in Massachusetts |

An address is in Massachusetts when its ZIP starts with 01, 020 to 027 or 055, or is
02861 (a Rhode Island ZIP that reaches into Massachusetts). Any other ZIP with
`state="MA"` is refused as unknown. The result's `source` is `state-rate`.

## Product taxability: `taxability.csv`

- Clothing and shoes are exempt up to $175 an item; only the amount over $175 is taxed
  (the `above 175` rule).
- Grocery food, packaged candy and drinks sold to take away, water, prescription
  medicine and newspapers are exempt. Vitamins and medicine sold without a
  prescription are taxed.
- Music, video and reading material delivered electronically are not taxed. Software
  is taxed however it is delivered, including SaaS.
- Shipping stated separately is not taxed.

Meals (`prepared_food`) are taxed at the state's 6.25%. Not included yet: the 0.75%
local meals excise that many cities and towns add, Boston among them. Adding it needs
the Department of Revenue's list of the places that have adopted it, matched to ZIP
codes, so a seller of meals would under-collect by 0.75% there until then.

Not covered: telecommunications, and the other local excises (rooms, short-term
rentals, cannabis).

These rules were researched from the General Laws and Department of Revenue guidance in
December 2026 and should be checked by the client or a tax adviser before going live.
