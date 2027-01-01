# Tax Engine

A US sales tax engine. Give it a shipping address and a cart; it returns the
sales tax for each line, broken down by state, county, city and special district.

## What it does

- Looks up the tax rates for an address by ZIP code (state, county, city, special district).
- Taxes only the states you collect in; every other state gets 0 tax.
- Taxes a whole cart: line items, quantities, discounts and shipping.
- Applies each state's product rules by category (e.g. in Washington food
  is exempt and clothing is taxed). Categories use the Streamlined Sales Tax
  (SST) definitions, so they mean the same in every state. Washington, Ohio,
  Georgia, North Carolina, Indiana, Michigan, New Jersey, Wisconsin,
  Minnesota, Utah, Arkansas, Tennessee, Rhode Island, Kentucky, Nevada, Wyoming, West Virginia, Vermont, North Dakota, South Dakota, Kansas, Oklahoma, Nebraska, Iowa, Connecticut, Maine, Maryland, Massachusetts, Pennsylvania, Virginia, South Carolina, Florida, Missouri, Mississippi, Illinois, New York, Texas, California, Alabama, Arizona, Idaho, Hawaii, New Mexico, Alaska and the District of Columbia have rules so far.
- Rounds money to the cent, half up, per line, using exact decimals (never floats).
- Records which rate table version was used, so every result can be traced.

## How it fits into other systems

The engine has one input format and one output format, and knows nothing about
who is calling it. Any checkout, invoicing or billing system can use it by
converting its order into the engine's input and reading the result back.

    your system  ->  adapter  ->  Tax Engine  ->  tax result  ->  adapter  ->  your system

Adapters live outside the `taxengine` package, so adding one never changes the
tax logic.

## Use it from code

```python
from taxengine import TaxEngine, address_resolvers

engine = TaxEngine(collect_in={"WA"}, resolvers=address_resolvers())
result = engine.calculate("98101", "100.00", state="WA")

result.total_tax       # Decimal("10.55")
result.combined_rate   # Decimal("0.10550")
result.layers          # tax per layer: state, local
result.rate_version    # "dor-20261001", the DOR quarter used
```

**Input:** ZIP code, amount, and the address's state. The state is needed for
the ~80 ZIPs that cross a state line, and to give 0 tax outside the states you
collect in.

**Output:** a `TaxResult` with the combined rate, total tax, the tax for each
layer, and the rate table version. The total always uses the combined rate; the
layers are the breakdown.

### A whole cart

```python
from taxengine import CartLine, TaxEngine, calculate_cart

engine = TaxEngine(collect_in={"WA"})
cart = calculate_cart(engine, "98101", "WA", [
    CartLine("shirt", "25.00", quantity=2, discount="5.00", category="clothing"),
    CartLine("bread", "5.00", category="food_and_food_ingredients"),
], shipping="8.00")

cart.total_tax   # Decimal("5.51"): shirt 4.75 + bread 0 + shipping 0.76
cart.lines       # per line: category, taxed or exempt, and its TaxResult
```

Each line is taxed and rounded on its own. Shipping follows the state's rule;
in Washington it is taxed in the same share as the goods (here 90% of the
goods by price are taxable, so 90% of the shipping is).

## Product categories

Which products are taxed is set per state in `taxengine/states/<state>/taxability.csv`,
one row per category, each with the official source it comes from. Every
category name is official: an SST definition first, a Stripe tax code for what
SST doesn't define (e.g. SaaS), or the state's own law for what neither
defines (e.g. printed newspapers in WA). Products without a category are
`general` and taxed; unknown names are refused, never guessed.

The full list, how a product's category is found (metadata, then the Stripe
tax code) and how to add a state are in
[docs/product-categories.md](docs/product-categories.md).

## Many businesses (Stripe Marketplace)

When businesses install the app, each one's events reach the same webhook with
their Stripe account id. `backend/` keeps the list of installed accounts and
their settings in Supabase, and taxes each business's invoices for that account.
Setup is in [docs/supabase.md](docs/supabase.md). The app itself (manifest,
permissions, settings page) is in `stripe-app/`; how to upload and install it
is in [docs/stripe-app.md](docs/stripe-app.md).

## Adapters

Adapters live in `adapters/` and only translate; the tax logic stays in
`taxengine/`.

### Stripe invoices (test mode)

`adapters/stripe_invoice_tax.py` adds the engine's tax to a draft Stripe invoice,
one tax line per layer, using Stripe's
[manual tax amounts](https://docs.stripe.com/invoicing/taxes/manual-tax-amounts).
It taxes the shipping address, or the billing address if there is none, on
each line's amount after discounts. Each line's product category comes from
`tax_category` metadata (on the line, its invoice item or its product), e.g.
`tax_category=food_and_food_ingredients`. If there is none, the product's Stripe
tax code is used (`txcd_30011000` Clothing becomes `clothing`; the list is in
`adapters/stripe_tax_codes.py`), and anything else is `general`. Lines with
`tax_category=delivery_charges` are delivery charges.

`stripe_tax_webhook.py` does this automatically, the way a tax app does. Stripe tells
it whenever a draft invoice is created (for example a subscription renewal) or
an item on a draft is added, changed or removed, and it recalculates that
invoice's tax. So an invoice you build in the Dashboard already has its tax
when you press Send. Tax only changes on drafts; sent invoices are left alone.

Try it on your computer (in two PowerShell windows, both with STRIPE_SECRET_KEY
set to a test key, `sk_test_...`):

    pip install -r requirements.txt
    stripe listen --api-key $env:STRIPE_SECRET_KEY --events invoice.created,invoice.updated,invoiceitem.created,invoiceitem.deleted --forward-to localhost:4242/webhook
    # it prints a whsec_... secret
    $env:STRIPE_WEBHOOK_SECRET = "whsec_..."
    python stripe_tax_webhook.py

To run it all the time, host it on Vercel (`api/vercel_handler.py`, set up in `pyproject.toml`):
[docs/hosting.md](docs/hosting.md) walks through it, including registering the
webhook in the Stripe Dashboard. Any server that runs Python also works (set
`HOST=0.0.0.0`, `PORT`, `STRIPE_SECRET_KEY` and `STRIPE_WEBHOOK_SECRET`).

### Monthly report

Each invoice the engine taxes keeps a small record in its metadata (keys starting
`tax_engine_`): the DOR location code, gross and taxable sales, and the state and
local tax. `monthly_tax_report.py` adds them up for a month, per location code, which is
what Washington's excise tax return asks for:

    python monthly_tax_report.py 2026-11                  # print the table
    python monthly_tax_report.py 2026-11 --csv nov.csv    # also save a CSV

An invoice counts in the month it was finalized; drafts and voided invoices are
left out. A credit note (a refund or credit on an invoice) counts in the month it
was issued and is taken off its invoice's location, even if the invoice was in an
earlier month. Invoices taxed before this record existed are listed separately.
Check the figures before filing.

## Rate data

Washington rates come only from the Department of Revenue's quarterly files in
`taxengine/states/washington/dor-files/`, kept up to date by a monthly GitHub
Action (see the next section). Ohio rates come only from the rate and boundary
files Ohio publishes through the Streamlined Sales Tax (SST) site each quarter,
in `taxengine/states/ohio/sst-files/`, also updated by a monthly Action; see
[taxengine/states/ohio/README.md](taxengine/states/ohio/README.md). Georgia,
North Carolina, Wisconsin, Minnesota, Utah, Arkansas, Tennessee, Nevada, Wyoming, West Virginia, Vermont, North Dakota, South Dakota, Kansas, Oklahoma, Nebraska and Iowa work the same way from their own SST files, and Missouri from its Department of Revenue's files in the same layout (see
[taxengine/states/georgia/README.md](taxengine/states/georgia/README.md) and
[taxengine/states/north_carolina/README.md](taxengine/states/north_carolina/README.md)).
Indiana, Michigan, New Jersey, Rhode Island and Kentucky have one rate everywhere, so only their SST rate files are kept
(`flat=True`; see [taxengine/states/indiana/README.md](taxengine/states/indiana/README.md)).
Connecticut, Maine, Maryland, Massachusetts, Mississippi, Texas, Alabama, Idaho and DC are not SST members: each has one rate set in statute and no local
taxes, so the rate is in its `__init__.py` with the law it comes from (`taxengine/shared/flat_state.py`;
see [taxengine/states/connecticut/README.md](taxengine/states/connecticut/README.md); Texas adds the 1.75% single local
use tax rate a remote seller can elect, see [taxengine/states/texas/README.md](taxengine/states/texas/README.md); Alabama
uses the flat 8% its remote sellers' program charges, see [taxengine/states/alabama/README.md](taxengine/states/alabama/README.md);
Idaho leaves out its resort cities' taxes, which each city runs itself, see [taxengine/states/idaho/README.md](taxengine/states/idaho/README.md)). Pennsylvania,
Virginia, South Carolina, Florida, New York, California, Arizona and New Mexico work the same way, plus a local sales tax by county or city, Hawaii
its general excise tax with a surcharge by county, and Massachusetts
a local meals excise by town; each keeps its places and their rates in its folder
(`taxengine/shared/local_tax.py`; see [taxengine/states/pennsylvania/README.md](taxengine/states/pennsylvania/README.md),
[taxengine/states/virginia/README.md](taxengine/states/virginia/README.md),
[taxengine/states/south_carolina/README.md](taxengine/states/south_carolina/README.md),
[taxengine/states/florida/README.md](taxengine/states/florida/README.md),
[taxengine/states/new_york/README.md](taxengine/states/new_york/README.md),
[taxengine/states/california/README.md](taxengine/states/california/README.md),
[taxengine/states/arizona/README.md](taxengine/states/arizona/README.md),
[taxengine/states/hawaii/README.md](taxengine/states/hawaii/README.md),
[taxengine/states/new_mexico/README.md](taxengine/states/new_mexico/README.md)
and [taxengine/states/massachusetts/README.md](taxengine/states/massachusetts/README.md)). Illinois
rates come by street address from its Department of Revenue's address file, made small by
its `update_rates.py` (see [taxengine/states/illinois/README.md](taxengine/states/illinois/README.md)). Alaska
has no state tax: each member city and borough of its Remote Seller Sales Tax Commission
taxes at its own rate, with its own exemptions and tax caps, found by street address
through the commission's lookup or by ZIP code and city (see
[taxengine/states/alaska/README.md](taxengine/states/alaska/README.md)). The SST
reader is shared, so another SST member state is a folder with a one-line
`__init__.py` (`taxengine/shared/sst_state.py`) and its `taxability.csv`. There is
no other rate table in the repo. For
other states, put ZIP-code rate tables (one `TAXRATES_ZIP5_<STATE>*.csv` per
state) in `data/zip5/`, or point `TAXENGINE_RATES_DIR` / `--rates-dir` at
another folder. See `data/README.md`.

Things to know about the data:

- ZIPs that cross a state line appear in two states' files; the engine asks for the state instead of guessing.
- No-tax states are included with 0% rates.
- Leading zeros matter (Boston is `02108`); the engine pads ZIPs back to 5 digits.
- One ZIP can cover more than one city or county, so a ZIP-based rate can be the wrong city's. For
  Washington, rates by street address fix this (next section).

## Rates by street address

A state can have a resolver that finds the rate from the full address. When it
finds one, that rate is used; otherwise the engine falls back to the ZIP table.

```python
from taxengine import Address, TaxEngine, address_resolvers

engine = TaxEngine(collect_in={"WA"}, resolvers=address_resolvers(use_web_lookup=True))
home = Address("450 110th Ave NE", "Bellevue", "WA", "98004")
engine.calculate("98004", "100", "WA", address=home).total_tax   # 10.30, Bellevue; the ZIP alone gives Seattle's 10.55
```

Washington's resolver uses the Department of Revenue (DOR) in this order:

1. the quarterly ZIP+4 file, when the ZIP has 9 digits and the file is in `taxengine/states/washington/dor-files/`;
2. DOR's [address lookup service](https://dor.wa.gov/wa-sales-tax-rate-lookup-url-interface), when there is a street (needs the network);
3. the ZIP table.

The result's `source` says which was used (`dor-zip4`, `dor-address` or `zip5`).
A failed lookup logs a warning. `calculate_cart` takes the same `address=`, and
the Stripe adapter passes the invoice's street address. The webhook turns the
DOR lookup on (`TAXENGINE_DOR_LOOKUP=0` turns it off).

## Quick start

    python calculate_tax.py 60601 100 --state IL
    python calculate_tax.py 88240 59.99 --state TX
    python calculate_tax.py 60601 100 --state IL --collect-in IL
    python calculate_tax.py 98101 4.50 --state WA --category food_and_food_ingredients
    python calculate_tax.py 98004 100 --state WA --street "450 110th Ave NE" --city Bellevue
    python -m unittest -v

The engine needs no extra libraries (Python 3.10+); the Stripe parts need
`pip install -r requirements.txt`.

## Project layout

    calculate_tax.py          work out the tax for a ZIP or address from the command line
    stripe_tax_webhook.py     add our tax to Stripe invoices automatically
    monthly_tax_report.py     monthly tax report per location, from Stripe invoices
    api/vercel_handler.py     runs the webhook on Vercel; pyproject.toml points Vercel to it

    taxengine/                the engine (no platform code)
      shared/                   what every state uses
        tax_calculator.py         rate lookup by ZIP and the tax calculation
        rate_files.py             what every state's rate files use: CSV, zip and spreadsheet reading, downloads, quarters
        sst_files.py              rates by address from Streamlined Sales Tax rate and boundary files
        sst_update.py             downloads an SST state's files each quarter
        sst_state.py              sets up an SST state from its code, name and FIPS number
        flat_state.py             sets up a state with one rate set in statute and no local taxes
        local_tax.py              a local tax set by place (PA, VA, SC, FL and NY counties, Massachusetts meals)
        county_names.csv          county names by FIPS code, for every state
        cart_tax.py               tax for a whole cart: lines, discounts, shipping
        product_taxability.py     reads each state's product rules
      states/                   one folder per state; __init__.py lists them
        washington/               WA only (see its README.md)
          address_rates.py          rates by street address, from the Department of Revenue
          taxability.csv            which product categories are taxed in WA
          dor-files/                DOR's quarterly rates file
        ohio/                     OH only (see its README.md)
          taxability.csv            which product categories are taxed in OH
          sst-files/                the quarter's rates and tax areas, from Ohio's SST files
        georgia/                  GA only, same shape as ohio/ (see its README.md)
        north_carolina/           NC only, same shape as ohio/ (see its README.md)
        wisconsin/                WI only, same shape as ohio/ (see its README.md)
        minnesota/                MN only, same shape as ohio/ (see its README.md)
        utah/                     UT only, same shape as ohio/ (see its README.md)
        arkansas/                 AR only, same shape as ohio/ (see its README.md)
        tennessee/                TN only, same shape as ohio/, plus its single article rule
        nevada/                   NV only, same shape as ohio/ (see its README.md)
        wyoming/                  WY only, same shape as ohio/ (see its README.md)
        west_virginia/            WV only, same shape as ohio/ (see its README.md)
        iowa/                     IA only, same shape as ohio/ (see its README.md)
        nebraska/                 NE only, same shape as ohio/ (see its README.md)
        oklahoma/                 OK only, same shape as ohio/ (see its README.md)
        kansas/                   KS only, same shape as ohio/ (see its README.md)
        missouri/                 MO only, same shape as kansas/, from the state's own files (update_dor_files.py)
        mississippi/              MS only: same shape as connecticut/, groceries at 5%
        illinois/                 IL only: rates by street address from the state's address file (update_rates.py),
                                  with grocery and drug rates of their own
        south_dakota/             SD only, same shape as ohio/ (see its README.md)
        north_dakota/             ND only, same shape as ohio/ (see its README.md)
        vermont/                  VT only, same shape as ohio/ (see its README.md)
        indiana/                  IN only: one rate everywhere, from its SST rate file
        michigan/                 MI only: same shape as indiana/
        new_jersey/               NJ only: same shape as indiana/
        kentucky/                 KY only: same shape as indiana/
        rhode_island/             RI only: same shape as indiana/, clothing taxed above $250 an item
        connecticut/              CT only: one rate set in statute (see its README.md)
        maine/                    ME only: same shape as connecticut/
        maryland/                 MD only: same shape as connecticut/
        massachusetts/            MA only: like connecticut/, plus the local meals excise by town
        district_of_columbia/     DC only: same shape as connecticut/, with a dated rate change
        pennsylvania/             PA only: like connecticut/, plus Allegheny County's and Philadelphia's local tax
        virginia/                 VA only: like pennsylvania/, a local rate in every county and city, groceries at 1%
        south_carolina/           SC only: like virginia/, a local rate by county, groceries at the county's food rate
        florida/                  FL only: like south_carolina/, surtaxes with start and end days, capped at $5,000 an item
        new_york/                 NY only: like south_carolina/, a rate by county or city, clothing under $110 at its own rate
        texas/                    TX only: like connecticut/, plus the 1.75% single local use tax rate remote sellers elect
        alabama/                  AL only: like connecticut/, the flat 8% Simplified Sellers Use Tax for remote sellers
        california/               CA only: like new_york/, district taxes by city or unincorporated county, updated quarterly
        arizona/                  AZ only: like california/, county and city taxes, food at the city's food rate
        hawaii/                   HI only: like south_carolina/, general excise tax plus county surcharges, at the pass-on rates
        new_mexico/               NM only: like arizona/, gross receipts tax by city or county area, from a yearly schedule
        idaho/                    ID only: like connecticut/, 6% everywhere (resort city taxes are run by the cities)
    adapters/                 connections to other systems
      stripe_invoice_tax.py     puts the engine's tax on Stripe invoices
      stripe_monthly_report.py  totals the taxed Stripe invoices for a month
      stripe_tax_codes.py       Stripe product tax codes -> categories
    backend/                  businesses that installed the app (see docs/supabase.md)
      account_store.py          the accounts table, in Supabase (or in memory for tests)
      event_router.py           sends each Stripe event to the right business
      settings_api.py           the app's settings page reads and saves here
    stripe-app/               the Stripe App: manifest, permissions, settings page
    supabase/migrations/      the database tables, as SQL to run in Supabase
    docs/                     hosting, Supabase, the Stripe App, product categories
    data/                     optional ZIP-code rate tables for other states (see data/README.md)
    tests/                    shared tests; one folder per state (tests/ohio/ ...); samples in fixtures/

To add a state: for an SST member state, copy `taxengine/states/georgia/` (its
`__init__.py` is one `SstState(...)` line), write its `taxability.csv`, run
`python -m taxengine.shared.sst_update <code>` and add it to the matrix in
`.github/workflows/update-rates.yml`. Otherwise copy the shape of
`taxengine/states/washington/` (an `__init__.py` with `STATE`, `NAME` and
`TAXABILITY_FILE`, and a `taxability.csv`). Either way, add it to
`STATES` in `taxengine/states/__init__.py`. `tests/test_states.py` then checks it like
every other state, and the app's settings page lists it with no other change.
