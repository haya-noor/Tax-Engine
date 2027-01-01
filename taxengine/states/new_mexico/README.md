# New Mexico (NM)

New Mexico has no sales tax. It has a gross receipts tax (GRT) on a business's receipts:
4.875% for the state (NMSA 7-9-4), plus local option taxes that every county and city adds,
for a total of 5.25% to about 9.4% by place. Since July 2021 the tax on goods shipped to a
buyer is charged where they're delivered (NMSA 7-1-14), so the engine charges the
delivery address's rate. The tax is on the business, but it may pass it on to the buyer,
and it almost always does. It works like [arizona/](../arizona/README.md): one state rate
plus a local rate by city or by county area (`taxengine/shared/local_tax.py`).

A remote seller, one with no physical presence in New Mexico, owes the tax once its
taxable receipts from New Mexico passed $100,000 in the previous calendar year.
Marketplaces collect for their sellers.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: the state rate, and which ZIP codes are in it |
| `local_tax.csv` | each city's and county area's local rate, with the day it starts (made by `update_local_tax.py`) |
| `zip_towns.csv` | the cities and county areas each ZIP code reaches into (made by `update_local_tax.py` from the Census Bureau's 2020 ZIP files) |
| `update_local_tax.py` | rebuilds the two files above from the Taxation and Revenue Department's rate schedule: `python -m taxengine.states.new_mexico.update_local_tax` |
| `taxability.csv` | which product categories are taxed in New Mexico |

**Where the rates come from.** The Department publishes one rate schedule a year, from
July 1 to June 30, as a spreadsheet of every county's area outside its cities ("Remainder
of County") and every city, with its location code and total rate. `local_tax.csv` holds
each rate less the state's 4.875%. The rate update workflow runs it with the other states.
A new schedule is normally published in June for July 1; a change can also start in
January in an emergency.

**Places the engine doesn't outline.** The schedule also lists tribal lands (sales to
tribal members there are often not taxed), tax increment districts, airports and
industrial parks. No ZIP code outlines them, so an address there gets its city's or
county's rate. Their rates mostly match it. A few cities reach into two counties (Rio
Rancho, Edgewood, Española, Mosquero); each gets the rate of the county most of it is in.

An address is in New Mexico when its ZIP starts with 870 to 884, or is one of the Texas,
Colorado and Arizona ZIPs that reach into it (79835, 79837, 79922, 81120, 81137, 86504,
86514 and 86515).

## Product taxability: `taxability.csv`

The GRT reaches goods, services and licenses alike.

- Groceries are taxed when sold online. Only retail food stores that qualify for SNAP may
  deduct their food sales (7-9-92), so an online grocer that is one should mark its food
  nontaxable. Candy, soft drinks, water, supplements and prepared food are taxed.
- Prescription drugs are deductible (7-9-73.2); medicines sold without one are taxed.
- Clothing is taxed (outside the August back-to-school tax holiday, which isn't covered).
- Software however delivered, SaaS, and digital movies, music and e-books are taxed.
- Newspapers are deductible, printed (7-9-64) or published online (7-9-63).
- Shipping and handling is part of the seller's gross receipts and taxed.

These rules were researched from the Department's FYI-105 (Gross Receipts and
Compensating Taxes: An Overview) in January 2027 and should be checked by the client or a
tax adviser before going live.
