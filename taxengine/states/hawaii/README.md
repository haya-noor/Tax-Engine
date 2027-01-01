# Hawaii (HI)

Hawaii has no sales tax. It has a general excise tax (GET) of 4% on a business's gross
receipts (HRS 237-13), and each county adds a 0.5% surcharge (HRS 237-8.6) except Kalawao.
The tax is on the business, not the buyer, but a business may pass it on to its customers
on the invoice, and almost all do. The engine charges what the Department of Taxation
allows it to pass on. It works like [south_carolina/](../south_carolina/README.md): one state rate plus a rate by
county (`taxengine/shared/local_tax.py`).

**The rate passed on is higher than the tax rate.** The tax is on gross receipts, the tax
passed on included, so a business that passes on 4% still owes tax on that 4%. The most it
may pass on is 4% / 96% = 4.166%, or 4.5% / 95.5% = 4.712% where a county surcharge applies
(Tax Facts 37-1, Tax Announcement 2023-05). The engine uses those rates: 4.166% state plus
0.546% county. Passing on more than the tax actually owed is against consumer protection law.

| County | Surcharge | Pass-on rate |
|---|---|---|
| Honolulu (Oahu) | 0.5% since 2007 | 4.712% |
| Hawaii (Big Island) | 0.5% since 2020 | 4.712% |
| Kauai | 0.5% since 2019 | 4.712% |
| Maui | 0.5% since 2024 | 4.712% |
| Kalawao | none | 4.166% |

Every surcharge ends on December 31, 2030, as the counties' ordinances stand; from 2031 the
engine charges 4.166% everywhere unless the rates are updated.

A remote seller, one with no physical presence in Hawaii, owes the tax once its sales into
Hawaii pass $100,000 or 200 transactions in the current or previous year, and out-of-state
sellers pay the county surcharge too. Marketplaces collect for their sellers (TIR 2019-03).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: the pass-on rate, each county's surcharge, and which ZIP codes are in it |
| `local_tax.csv` | each county's surcharge, with the day it starts and ends (made by `update_local_tax.py`) |
| `zip_towns.csv` | the counties each ZIP code reaches into (made by `update_local_tax.py` from the Census Bureau's 2020 ZIP to county subdivision file) |
| `update_local_tax.py` | rebuilds the two files above: `python -m taxengine.states.hawaii.update_local_tax` |
| `taxability.csv` | which product categories are taxed in Hawaii |

An address is in Hawaii when its ZIP starts with 967 or 968. Every ZIP lies in one county;
96742 (Kalaupapa) is Kalawao County.

## Product taxability: `taxability.csv`

The GET reaches nearly every business receipt: goods, services and intangibles.

- Groceries are taxed; only food paid for with SNAP or WIC is exempt, which the engine
  doesn't see. Candy, soft drinks, water, supplements and prepared food are taxed.
- Prescription drugs are exempt (HRS 237-24.3(6)); medicines sold without one are taxed.
- Clothing, software however delivered, SaaS, digital movies, music, e-books and news, and
  printed newspapers are all taxed.
- Shipping and handling is part of the seller's gross receipts and taxed.

These rules were researched from the Department of Taxation's Tax Facts, brochures and its
list of exemptions in January 2027 and should be checked by the client or a tax adviser
before going live.
