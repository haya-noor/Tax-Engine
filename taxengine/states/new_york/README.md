# New York (NY)

New York's 4% state tax (Tax Law 1105) plus the local tax of the county, or of the city
where a city has its own rate, and the 3/8% Metropolitan Commuter Transportation
District tax in New York City and the counties around it. Combined rates run from 7% to
8 7/8%. New York works like [south_carolina/](../south_carolina/README.md): the state rate
in `__init__.py` and a local rate by place (`taxengine/shared/local_tax.py`).

| File | What it is |
|---|---|
| `__init__.py` | registers the state; `COUNTY_RATES` and `CITY_RATES` are Publication 718 and 718-C |
| `local_tax.csv` | each county's, New York City's and each rate-setting city's local rate, clothing rate and reporting code |
| `zip_towns.csv` | the counties and cities each ZIP code reaches into, largest first |
| `update_local_tax.py` | rebuilds both from the dictionaries and the Census Bureau's ZIP file |
| `taxability.csv` | which product categories are taxed in New York |

New York City is its five counties (the boroughs). Eighteen cities set a rate of their
own in place of their county's: Yonkers (8 7/8%, 1/2% more than the rest of Westchester),
Mount Vernon, New Rochelle, White Plains, Rome, Utica, Saratoga Springs, Glens Falls,
Norwich, and others at their county's rate. An address is in a city when its city names
it and its ZIP reaches into it, else in the place covering most of its ZIP. Each place's
invoice line names its reporting code for the sales tax return.

When Publication 718 changes (it says which rates changed in bold italics), update the
dictionaries and run `python -m taxengine.states.new_york.update_local_tax`.

## Clothing

Clothing and shoes under $110 an item or pair pay no state tax (the `reduced under 110`
rule). New York City and ten counties exempt them from their local tax too; elsewhere
they pay the local rate in Publication 718-C, which is the `reduced` column of
`local_tax.csv` (Norwich charges 1 1/2% though Chenango County charges nothing). At $110 or
more they pay the full rate. The price is per item: a line of six $20 pairs of socks is
under $110.

## Product taxability: `taxability.csv`

- Groceries, vitamins and supplements, and prescription and nonprescription drugs are
  exempt. Candy, soft drinks, bottled water and prepared food are taxed.
- Downloaded movies, music and e-books are not taxed. Prewritten software is taxed however
  it is delivered, SaaS included (TB-ST-128).
- Newspapers and periodicals are exempt, and so are electronic news services up to a cap
  of $4,545 a sale.
- One shipping charge on a bill with any taxed goods is taxed in full; shipping for only
  exempt goods is not (the `with taxed goods` rule, TB-ST-838).

Not covered: New York City's own taxes that are not sales taxes, and the sales tax holiday
New York no longer holds.

These rules were researched from the Department of Taxation and Finance's publications
and bulletins in December 2026 and should be checked by the client or a tax adviser
before going live.
