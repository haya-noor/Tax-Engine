# Pennsylvania (PA)

Pennsylvania's sales tax is 6% everywhere (72 P.S. 7202). Two places add a local sales
tax on the same sales: **Allegheny County 1%** (7% in all) and **Philadelphia 2%** (8%).
Since January 1, 2026 (Act 21 of 2026, enforced from October 1, 2026) the local tax goes
by where the sale is delivered, so every seller that collects Pennsylvania's 6% also
collects it on deliveries into those two places, wherever the seller is
([Department of Revenue](https://www.pa.gov/agencies/revenue/resources/tax-types-and-information/sales-use-and-hotel-occupancy-tax/local-sales-tax.html)).
Pennsylvania is not a Streamlined Sales Tax member, so the state rate is set in
`__init__.py` with its law, the same way as [connecticut/](../connecticut/README.md).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, rate, ZIP codes, and the two county rates |
| `taxability.csv` | which product categories are taxed in Pennsylvania |
| `local_tax.csv` | every city, borough and township in Allegheny County and Philadelphia, with its rate |
| `zip_towns.csv` | the cities, boroughs and townships each ZIP code reaches into, largest first |
| `update_local_tax.py` | rebuilds the two files above from the Census Bureau and `COUNTY_RATES` |

An address is in Pennsylvania when its ZIP starts with 15 to 18 or 190 to 196. Any other
ZIP with `state="PA"` is refused as unknown. The result's `source` is `state-rate`.

## Local sales tax

The place comes from the address, the same way as Massachusetts's meals tax
(`taxengine/shared/local_tax.py`):

- If the invoice's city names a city, borough or township the ZIP reaches into, that
  place is used. 30 ZIP codes cross the Allegheny or Philadelphia county line (15003
  Ambridge is in Beaver County, Leetsdale in Allegheny), so the city decides there.
- Otherwise the place covering most of the ZIP is used. A postal city that isn't a
  place, such as Pittsburgh for ZIP 15237 (Ross Township), goes by the ZIP.
- A PO box ZIP, which the Census doesn't map, uses the city if it names one place in the
  state. If not, it gets the rate that every ZIP sharing its first three digits has
  (every 152 ZIP is in Allegheny County), or else Philadelphia's 2%, so the tax is never
  under-collected.

The invoice shows the local tax as its own line, named for the county. To check with an
adviser: in a ZIP split by the county line, an address whose city is a village rather
than a place (Wyndmoor in 19118, mostly Philadelphia) gets the rate of the larger side.

`zip_towns.csv` comes from the Census Bureau's 2020 ZIP code (ZCTA) to county subdivision
file; `local_tax.csv` lists the places in the two counties. Rebuild both with
`python -m taxengine.states.pennsylvania.update_local_tax` if a county's rate changes
(edit `COUNTY_RATES` first) or the Census publishes new boundaries.

## Product taxability: `taxability.csv`

From the Department of Revenue's Retailers' Information (REV-717) and its digital
products guidance:

- Everyday clothing and shoes are exempt. Formal wear, sports clothing and fur articles
  are taxed: give those products the `general` category. Accessories, handbags, wallets
  and jewelry are taxed.
- Grocery food, candy and gum, unflavored water, vitamins and supplements, and medicine
  (with or without a prescription) are exempt. Soft drinks and prepared food are taxed.
- Digital products (video, music, e-books, apps) and canned software are taxed however
  they are delivered, including SaaS (Act 84 of 2016; Letter Ruling SUT-12-001).
- Newspapers and magazine subscriptions are exempt, printed or digital.
- Shipping and handling are part of the taxable price, so they are taxed in the same
  share as the goods delivered.

Not covered: Pennsylvania's taxed services (such as cleaning, lawn care and help
supply), motor vehicle rentals, hotel occupancy tax, and Philadelphia's beverage tax,
which the distributor pays.

These rules were researched from the Department of Revenue's guidance in December 2026
and should be checked by the client or a tax adviser before going live.
