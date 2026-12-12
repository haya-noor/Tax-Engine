# Georgia (GA)

Everything specific to Georgia. It works exactly like Ohio (see
`taxengine/states/ohio/README.md`): the rates come from the Streamlined Sales Tax
(SST) rate and boundary files Georgia posts each quarter, read by the shared code in
`taxengine/shared/` (`sst_files.py`, `sst_update.py`, `sst_state.py`).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (13), and the name of Atlanta's city tax |
| `taxability.csv` | which product categories are taxed in Georgia |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

County names on invoices come from the shared `taxengine/shared/county_names.csv`.

## Where the rate comes from

Georgia's sales tax is the 4% state rate plus county taxes (LOST, SPLOST, ESPLOST,
TSPLOST and others; the file gives one combined county rate), plus a city tax in
Atlanta (1.9%) and a few other cities, and a few special districts.
In Q1 2027 Atlanta is 8.9%, Savannah 7%, Columbus 9%; Georgia's rates run from 6% to 9%.

For an address the engine tries the street range, then the ZIP+4, then the ZIP, as
in Ohio. 822 of Georgia's 1,261 ZIPs sit in one tax area. For the 439 that cross a
line, a ZIP-only lookup uses Georgia's own ZIP-level assignment, which is the lowest
rate in the ZIP (what SST sets for five-digit lookups), so send the street address
whenever you have it. In a check of 2,000 random Georgia street ranges, all 2,000
were given the right rate.

The SST site posts only each state's latest files. When Georgia was added (December
2026) that was Q1 2027, so until January 1, 2027 the tax areas come from the Q1 2027
file while the rates are the ones in effect today (the rate file has each rate's dates).

## Groceries: the `reduced` rule

Georgia exempts food for home consumption from the 4% state tax, but county and city
taxes still apply (O.C.G.A. 48-8-3(57)), with a few exceptions such as a county's
homestead option tax (EHOST).
The rate file gives a separate food rate for every jurisdiction, so the rule for food,
candy, soft drinks and unsweetened bottled water is `reduced`: the engine uses the food
rate (Atlanta: 4.9% instead of 8.9%) and the invoice shows no state line for it.

## Files: `sst-files/` (updated automatically)

    python -m taxengine.shared.sst_update GA

A GitHub Action (`.github/workflows/update-rates.yml`) runs it on the 3rd of every
month and opens a pull request listing the rate changes.

## Product taxability: `taxability.csv`

Notable rules:

- Candy and soft drinks are food in Georgia (its definition doesn't exclude them,
  O.C.G.A. 48-8-2(16)), so they pay local tax only. Dietary supplements and prepared
  food are fully taxed.
- Software as a service and software downloaded electronically are not taxed;
  software on a disc is.
- Since January 1, 2024, digital goods bought to keep (downloaded movies, music,
  e-books, digital newspapers) are taxed (O.C.G.A. 48-8-30, Rule 560-12-2-.118).
  A subscription that ends access when it ends is not taxed: tag those products
  `nontaxable`. Untagged digital products are taxed, so tax is never under-collected.
- Printed newspapers and magazines are taxed, subscriptions included (Rule 560-12-2-.77).
- Delivery is taxed in the share of taxed goods, at the full rate. When the goods are
  groceries the delivery charge may only owe local tax, so this can over-collect a
  little on grocery orders.

These rules were researched from the Georgia Code and Department of Revenue rules in
December 2026 and should be checked by the client or a tax adviser before going live.

## Things to know

- The engine taxes at the customer's address (destination), which is right for
  goods shipped to Georgia customers.
- Atlanta is the only city in the file named on invoices; other cities with their
  own tax show as "City" plus the Census place number.
