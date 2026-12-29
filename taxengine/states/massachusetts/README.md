# Massachusetts (MA)

Massachusetts's sales tax is 6.25% everywhere: cities and towns have no sales tax of
their own on goods (G.L. c. 64H, s. 2). Massachusetts is not a Streamlined Sales Tax
member, so there are no rate files: the rate is set in `__init__.py`, with the law it
comes from, the same way as [connecticut/](../connecticut/README.md).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, rate, and which ZIP codes are in it |
| `taxability.csv` | which product categories are taxed in Massachusetts |
| `meals_tax.csv` | the cities and towns with a local meals excise, and since when |
| `zip_towns.csv` | the towns each ZIP code reaches into, largest first |
| `update_meals_tax.py` | rebuilds the two files above from the Department of Revenue and the Census Bureau |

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

## Local meals excise

Meals (`prepared_food`, the `meals` rule) pay the state's 6.25% plus 0.75% in the
cities and towns that have adopted the local meals excise (G.L. c. 64L, s. 2): 272 of
351, Boston among them. The invoice shows it as its own line, named for the town.

The town comes from the address:

- If the invoice's city names a town the ZIP reaches into, that town is used. A ZIP
  can cover several towns, and some of those charge the excise while others don't.
- Otherwise the town covering most of the ZIP is used. That includes village names
  such as Florence, which is in Northampton.
- A PO box ZIP, which the Census doesn't map, uses the city if it names a town.
- When no town is found, the ZIP gets the rate that every ZIP sharing its first three
  digits has, or else 0.75%, so the tax is never under-collected.

`meals_tax.csv` comes from the Department of Revenue's
[Local Adoption of Meals Excise](https://dls-gw.dor.state.ma.us/reports/rdPage.aspx?rdReport=LocalOptions.Local_Options_Tax)
report. A town that adopts the excise later is charged from its effective date.
`zip_towns.csv` comes from the Census Bureau's 2020 ZIP code (ZCTA) to town file.
Rebuild both with `python -m taxengine.states.massachusetts.update_meals_tax` when
towns adopt the excise or drop it. The Department of Revenue publishes changes ahead of
the quarter they take effect.

Not covered: telecommunications, and the other local excises (rooms, short-term
rentals, cannabis).

These rules were researched from the General Laws and Department of Revenue guidance in
December 2026 and should be checked by the client or a tax adviser before going live.
