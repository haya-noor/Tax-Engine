# Virginia (VA)

Virginia's sales tax is 4.3% state tax (Va. Code 58.1-603) plus a 1% local tax in every
county and independent city (58.1-605), so 5.3% in most of the state. Some localities add
more ([Virginia Tax](https://www.tax.virginia.gov/sales-and-use-tax)):

| Where | Total | Added by |
|---|---|---|
| Northern Virginia, Hampton Roads, Central Virginia | 6% | a 0.7% regional tax (58.1-603.1) |
| James City County, Williamsburg, York County | 7% | Hampton Roads plus the 1% Historic Triangle tax (58.1-603.2) |
| Charlotte, Gloucester, Halifax, Henry, Northampton, Patrick and Pittsylvania counties, Danville | 6.3% | a 1% tax for school construction (58.1-605.1) |
| everywhere else | 5.3% | |

Groceries and essential hygiene products are taxed at 1% everywhere: no state tax and no
regional tax (58.1-611.1). Virginia is not a Streamlined Sales Tax member and the rates are
set in law, so they are in `__init__.py` (`LOCAL_RATE` and `ADDITIONAL`), the same way as
[pennsylvania/](../pennsylvania/README.md).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, rates, and which ZIP codes are in it |
| `taxability.csv` | which product categories are taxed in Virginia |
| `local_tax.csv` | every county and independent city with its local rate (1% to 2.7%) and grocery rate (1%) |
| `zip_towns.csv` | the counties and cities each ZIP code reaches into, largest first |
| `update_local_tax.py` | rebuilds the two files above from the Census Bureau and `__init__.py` |

An address is in Virginia when its ZIP starts with 201, 22, or 230 to 246, or is one of
four North Carolina or Tennessee ZIPs that reach into Virginia (27048, 28675, 37642,
37752). Any other ZIP with `state="VA"` is refused as unknown. The result's `source` is
`state-rate`.

## The county or city

Independent cities are not part of any county, and a ZIP often covers a city and the
county around it. The place comes from the address the same way as in
[pennsylvania/](../pennsylvania/README.md) (`taxengine/shared/local_tax.py`): the
invoice's city when it names an independent city the ZIP reaches into, otherwise the
county or city covering most of the ZIP. A PO box ZIP uses the city, or the rate that
every ZIP sharing its first three digits has (all 223 ZIPs are in Northern Virginia), or
else the highest rate. Around most cities the city and its county charge the same rate
(Fairfax, Richmond and Henrico, Williamsburg and James City), so the choice rarely
changes the tax. The invoice shows the 4.3% as the state line and the rest as one line
named for the county or city.

Rebuild `local_tax.csv` and `zip_towns.csv` with
`python -m taxengine.states.virginia.update_local_tax` after changing `ADDITIONAL`.
Since July 1, 2026 any county or city can adopt the 1% school construction tax by
referendum (2026 Appropriation Act), so check Virginia Tax's rate list each quarter.

## Product taxability: `taxability.csv`

- Grocery food, including candy, soft drinks in sealed containers and bottled water, is
  taxed at 1% (the `reduced` rule): Virginia uses the federal food stamp definition
  (Ruling 05-78). Vitamins and supplements are not food and are taxed in full (Tax
  Bulletin 13-5).
- Medicine is exempt, with or without a prescription (58.1-609.10).
- Clothing is taxed. Hot prepared food is taxed at the full rate. Not included: the meals
  taxes that counties and cities collect themselves from restaurants.
- Anything delivered electronically with no tangible medium is not taxed: downloads,
  e-books, streaming, downloaded software, SaaS and digital newspapers (58.1-609.5(1)).
  Software on a disk is taxed.
- Subscriptions to publications are exempt; single copies are taxed.
- Shipping stated separately is not taxed (23VAC10-210-6000).

Not covered: the 1% rate on essential hygiene products (diapers, feminine hygiene
products). They have no category of their own yet, so they are taxed at the full rate. Virginia sellers with a place of business in the state
collect the local tax of their own location, not the buyer's; this engine uses the
delivery address, which is the rule for remote sellers.

These rules were researched from the Code of Virginia and Virginia Tax guidance in
December 2026 and should be checked by the client or a tax adviser before going live.
