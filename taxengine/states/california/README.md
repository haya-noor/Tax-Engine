# California (CA)

California's statewide base rate is 7.25% (Rev. & Tax. Code 6051, 7203.1), and voters in
cities and counties have added district taxes of up to 4.5% more, so a sale costs 7.25%
to 11.75% depending on where it is delivered. The engine looks up the place an address is
in, the city or else the county's unincorporated area, and adds that place's district
taxes, shown as their own line on the invoice. It works like
[new_york/](../new_york/README.md), with local taxes by city and county
(`taxengine/shared/local_tax.py`).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: the base rate, and which ZIP codes are in it |
| `local_tax.csv` | each city's and unincorporated county area's district tax rate, and the day it starts |
| `zip_towns.csv` | the cities and unincorporated county areas each ZIP code reaches into, largest first |
| `update_local_tax.py` | rebuilds both files from the CDTFA's rate tables and the Census Bureau's ZIP files |
| `taxability.csv` | which product categories are taxed in California |

The rates are the California Department of Tax and Fee Administration's (CDTFA) table of
[rates by city and county](https://www.cdtfa.ca.gov/taxes-and-fees/sales-use-tax-rates.htm).
Rates change on the first day of a quarter, and the CDTFA posts the next quarter's table a
few weeks ahead, so the updater keeps both, each with its start day; the monthly
`update-rates` workflow runs it.

**Which place an address is in.** When the address's city is one the ZIP reaches into,
that city's rate applies. Otherwise the place that covers most of the ZIP's land does,
which is often the unincorporated county. Mailing cities aren't always the real city
(an address in unincorporated Florence-Graham can say "Los Angeles"), and a few district
taxes cover only part of a city or county, so a sale near a boundary can be off by a
district's rate. The CDTFA's [address lookup](https://maps.cdtfa.ca.gov/) gives the exact
rate for one address.

**Who owes district taxes.** A seller outside California owes California tax once its
sales into the state pass $500,000 a year, and then owes every district's tax too (Rev. &
Tax. Code 6203, 7262).

An address is in California when its ZIP starts with 900 to 961, or is one of the Nevada
and Oregon ZIPs that reach into it (89010, 89019, 89060, 89061, 89439, 97635).

## Product taxability: `taxability.csv`

- Groceries, candy and snack foods, still bottled water, and sweetened drinks that aren't
  carbonated are exempt food products. Carbonated soft drinks, sparkling water, dietary
  supplements and hot prepared food are taxed (Regulations 1602, 1603).
- Prescription medicines are exempt; medicines sold without a prescription are taxed
  (Regulation 1591).
- Clothing is taxed.
- Movies, music, e-books and software delivered electronically aren't tangible property,
  so they are not taxed, and nor is SaaS. Software on a disc or drive is taxed
  (Regulation 1502).
- Printed newspapers are taxed; digital-only subscriptions are not (Regulation 1590).
- Shipping by mail or common carrier, stated separately on the invoice, is not taxed up to
  what it costs the seller (Regulation 1628). A "shipping and handling" charge is taxed on
  its handling part, which the engine doesn't split out.

These rules were researched from the CDTFA's regulations in December 2026 and should be
checked by the client or a tax adviser before going live.
