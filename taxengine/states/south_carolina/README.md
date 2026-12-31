# South Carolina (SC)

South Carolina's sales tax is 6% state tax (S.C. Code 12-36-910) plus the local taxes of
the county the goods are delivered to, 0% to 3%, so 6% to 9% in all. The county rates are
in `__init__.py` (`COUNTY_TAXES`), as SCDOR's
[ST-575](https://dor.sc.gov/tax-index/sales-and-use/Sales%20Notices/ST575.pdf) (Rev. 2/5/26)
lists them:

| Total | Counties |
|---|---|
| 6% | Beaufort, Greenville, Oconee |
| 7% | 15 counties, such as York, Spartanburg, Lexington and Anderson |
| 8% | 25 counties, such as Richland, Horry, Aiken and Florence |
| 9% | Berkeley, Charleston, Jasper; and Myrtle Beach (Horry's 8% plus a 1% tourism tax) |

Every city charges its county's rate, except Myrtle Beach (`CITY_TAXES`). Unprepared
food pays no state tax (12-36-2120(75)), but most county taxes still apply to it: 0% to 2%
by county, the third number in `COUNTY_TAXES`. South Carolina is not a Streamlined Sales
Tax member, so it works like [virginia/](../virginia/README.md).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, rates, and which ZIP codes are in it |
| `taxability.csv` | which product categories are taxed in South Carolina |
| `local_tax.csv` | every county, and Myrtle Beach, with its local rate and unprepared food rate |
| `zip_towns.csv` | the counties each ZIP code reaches into, largest first, then Myrtle Beach where it reaches |
| `update_local_tax.py` | rebuilds the two files above from the Census Bureau and `__init__.py` |

An address is in South Carolina when its ZIP starts with 29. Any other ZIP with
`state="SC"` is refused as unknown. The result's `source` is `state-rate`.

## The county

The county comes from the address the same way as in
[pennsylvania/](../pennsylvania/README.md) (`taxengine/shared/local_tax.py`): the county
covering most of the ZIP, since city names are not county names. Columbia, Charleston
and some other cities lie in two counties, so the ZIP decides (Columbia's 29201 is in
Richland). A PO box ZIP with no city uses the rate every ZIP sharing its first three
digits has, or else the highest, 9% (3% on food). The invoice shows the 6% as the state
line and the rest as one line named for the county.

Myrtle Beach's tourism tax is charged when the invoice's city is Myrtle Beach and the ZIP
reaches into the city. Some addresses outside the city limits also have Myrtle Beach as
their postal city, so they pay 1% too much; the engine never under-collects by guessing.

Rebuild `local_tax.csv` and `zip_towns.csv` with
`python -m taxengine.states.south_carolina.update_local_tax` after changing the rates.
Counties start and end their taxes on May 1 after a vote, and SCDOR updates ST-575 for
it, so check it each spring.

## Product taxability: `taxability.csv`

- Unprepared food, meaning anything that can be bought with food stamps, pays the
  county's food rate only (the `reduced` rule). That includes candy, soft drinks and
  bottled water (Reg. 117-337). Vitamins and supplements are taxed in full.
- Only prescription medicine is exempt (12-36-2120(28)); nonprescription drugs are taxed.
- Clothing is taxed, except during the August sales tax holiday, which is not included.
  Prepared food is taxed at the full rate. Not included: the local hospitality taxes that
  counties and cities collect themselves from restaurants.
- Software, music, movies and e-books downloaded to keep are not taxed, since they are not
  tangible (Rev. Rul. 03-5). Software on a disk is taxed.
- Streaming and SaaS are taxed as communication services (Rev. Rul. 16-5; PLR 14-2).
  Streaming has no category of its own: tag it `general`. Digital newspapers are taxed as
  database access; printed newspapers are exempt (12-36-2120(8)).
- Shipping is taxed even when stated separately (12-36-90(2); Reg. 117-310), in the same
  share as the taxed goods.

Not covered: the 1% state tax exemption for buyers aged 85 or older (Rev. Rul. 16-9),
which depends on the buyer, not the product.

These rules were researched from SCDOR guidance in December 2026 and should be checked by
the client or a tax adviser before going live. The download rule for music, movies and
e-books is read from Rev. Rul. 03-5, which is about software; no SCDOR ruling names them.
