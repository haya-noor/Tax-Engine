# Washington (WA)

Everything specific to Washington. The shared engine is in `taxengine/shared/`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: its code, rules file and address resolver |
| `address_rates.py` | rates by street address from the Department of Revenue (DOR) |
| `taxability.csv` | which product categories are taxed in Washington |
| `dor-files/` | DOR's quarterly rate files, kept current by `dor_update.py` |
| `dor_update.py` | downloads DOR's files each quarter (run monthly by a GitHub Action) |

## Where the rate comes from

Every Washington rate comes from the Department of Revenue (DOR). `address_rates.py` tries, in order:

1. the ZIP+4 file in `dor-files/`, when the ZIP has 9 digits and that file is there;
2. DOR's address lookup service, when there is a street:
   `https://webgis.dor.wa.gov/webapi/AddressRates.aspx?output=text&addr=...&city=...&zip=...`;
3. `Zip5_YYQn.csv` in `dor-files/`: the location covering most of the 5-digit ZIP,
   made from DOR's ZIP+4 file. This is the backup when the lookup can't place the
   address or can't be reached.

If none of these knows the ZIP, the invoice gets an error rather than a rate from
another source. (Only without any `Zip5_` file does the engine fall back to the
shared ZIP-code tables in `data/`.)

## Product taxability: `taxability.csv`

`taxability.csv` says which product categories are taxed in Washington. A product is tagged with one category; untagged products are `general`.

| Column | Meaning |
|---|---|
| `category` | the tag used on products, e.g. `food_and_food_ingredients` |
| `basis` | where the name is defined: `sst`, `stripe` (a Stripe tax code) or `state_law` |
| `ref` | its id there: the SST number, the Stripe `txcd_` code, or the statute |
| `taxable` | `yes` (full local rate), `no` (exempt), `reduced` (the rate file's reduced rate, e.g. Georgia groceries pay local tax only), or for `delivery_charges` also `proportional` |
| `description` | what the category covers, in plain words |
| `source` | the official page or law the rule comes from |

The `delivery_charges` row says how shipping is taxed. `proportional` means
in the same share as the goods delivered, by price: a box with only food
ships tax-free, a box that is half clothing by price has half its shipping taxed.

Washington is an SST member, so its official answers for each SST category are
in its SST taxability matrix (https://dor.wa.gov/sites/default/files/2022-02/WATaxabilityMatrix.pdf).
These rules were researched from official sources in November 2026 and should
be checked by the client or a tax adviser before going live. States with no
`taxability.csv` tax `general` products and delivery charges in full; any other category raises an error so
nothing is taxed or exempted by guesswork.

## DOR files: `dor-files/` (updated automatically)

| File | What it is |
|---|---|
| `Rates_YYQn.csv` | DOR's location codes, names and rates for that quarter, as DOR publishes them |
| `Zip5_YYQn.csv` | one row per 5-digit ZIP: its main location code and rate; `SHARE` is how much of the ZIP that location covers (1 = all of it) |

DOR changes rates each quarter (January 1, April 1, July 1, October 1) and posts
the files about 30 days before, on
https://dor.wa.gov/taxes-rates/sales-use-tax-rates/downloadable-database

`dor_update.py` downloads this quarter's and next quarter's files, writes the two
files above and removes ended quarters:

```
python -m taxengine.states.washington.dor_update
```

A GitHub Action (`.github/workflows/update-rates.yml`) runs it on the 3rd of
every month and opens a pull request listing the rate changes. The folder can
hold two quarters at once: the engine uses the files in effect on the day it
calculates, so next quarter's rates can be merged early and switch over on the
first day of the quarter.

You can also drop DOR's ZIP+4 short file (from Zip4QnYYC.zip) here, unzipped, for
exact 9-digit ZIP lookups without the network. Files are recognised by their
columns, not their names.
