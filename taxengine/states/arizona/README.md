# Arizona (AZ)

Arizona's transaction privilege tax is 5.6% at the state level (A.R.S. 42-5010), and every
county and most cities add their own, so a remote retail sale costs 5.6% to about 11%
depending on where it is delivered. The Department of Revenue collects all of it, so a
remote seller files once. The engine looks up the place an address is in, the city or
else the county's unincorporated area, and adds that place's county and city taxes on
remote retail sales (business code 605), shown as one line on the invoice. It works like
[california/](../california/README.md) (`taxengine/shared/local_tax.py`).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: the state rate, and which ZIP codes are in it |
| `local_tax.csv` | each city's and unincorporated county area's county and city rate, and its food rate |
| `zip_towns.csv` | the cities and unincorporated county areas each ZIP code reaches into, largest first |
| `update_local_tax.py` | rebuilds both files from the Department's rate table and the Census Bureau's files |
| `taxability.csv` | which product categories are taxed in Arizona |

The rates come from the Department's monthly
[rate table](https://azdor.gov/business/transaction-privilege-tax/tax-rate-table), which
the monthly `update-rates` workflow downloads. A rate change the table shows ahead gets
its own row with the day it starts.

**Food for home consumption**, groceries, candy, soft drinks and bottled water, pays no
state or county tax. About 70 cities tax it, at their own food rate (code 606), so it is
the `reduced` rule here: the city's food rate, or nothing.

**Which place an address is in.** When the address's city is one the ZIP reaches into,
that city's rates apply; otherwise the place that covers most of the ZIP's land does. A
city that reaches into two counties, like Peoria, Sedona or Queen Creek, is charged the
county most of it is in. Tribal lands, the Palo special district, and the lower city rates
some cities charge on the part of one item's price over $5,000 aren't covered.

An address is in Arizona when its ZIP starts with 85 or 86, or is 84531, 84536 (Utah) or
87328 (New Mexico), which reach into Arizona. A remote seller owes Arizona tax once its
sales into the state pass $100,000 a year.

## Product taxability: `taxability.csv`

- Food for home consumption, including candy, soft drinks and bottled water, pays only
  the city's food rate (R15-5-1860). Dietary supplements and prepared food are taxed.
- Prescription drugs are exempt (42-5061(A)(8)); medicines sold without one are taxed.
- Software is taxed however it is delivered, and SaaS is a taxable rental of tangible
  property (ADP v. Arizona Department of Revenue, Court of Appeals, 2023). SaaS is charged
  the retail rate here; a few cities tax rentals at a different rate.
- Arizona has no statute on digital goods. Its courts treat digital content as tangible,
  so downloaded movies, music and e-books are taxed here. This is the least settled rule.
- Newspapers and periodicals are taxed (the publication classification, 42-5066).
- Shipping stated separately on the invoice is not taxed (R15-5-133).

These rules were researched from the Department's rate tables, rules and rulings in
January 2027 and should be checked by the client or a tax adviser before going live.
