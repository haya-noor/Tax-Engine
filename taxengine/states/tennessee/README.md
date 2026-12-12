# Tennessee (TN)

Everything specific to Tennessee. Its rates come from the Streamlined Sales Tax (SST) rate
and boundary files Tennessee posts each quarter, read by the shared code in
`taxengine/shared/` like Ohio's (see `taxengine/states/ohio/README.md`), plus Tennessee's
single article rule.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (47), the single article rule, big city names |
| `taxability.csv` | which product categories are taxed in Tennessee |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

Tennessee's sales tax is the 7% state rate plus a local rate of up to 2.75%. A city's rate
is its whole local tax, so invoices name the city (e.g. "City of Memphis") rather than the
county. Nashville adds a 0.5% transit surcharge (from 2025). In Q1 2027 Nashville and Memphis
are 9.75%, Knoxville and Chattanooga 9.25%; rates run from 9% to 9.75%.

With a street address the engine finds the exact tax area: in a check of 2,000 random street
ranges, 1,999 got the right rate (the other fell back to the ZIP). A ZIP-only lookup uses the
tax area covering most of the ZIP (`zip_level=False`).

## The single article rule

Local taxes apply only to the first $1,600 of the price of each single article, and a
2.75% state single article tax applies to the part between $1,600 and $3,200. So a $2,500
TV in Nashville owes 7% of $2,500 ($175), 2.75% local tax on $1,600 ($44) and 2.75% single
article tax on $900 ($24.75): $243.75. On the invoice the single article tax is its own
line, "State single article tax".

Each unit of an invoice line is one article (three $1,000 laptops are three articles under
$1,600). Digital products, software as a service and delivery charges are taxed in full by
local rates (`uncapped` in `__init__.py`).

## Groceries: the `reduced` rule

Food and food ingredients, soft drinks and bottled water pay a 4% state rate plus local
tax (Nashville's local food rate is 1.75% from November 2026), so 6.25% in Nashville.
Candy, dietary supplements and prepared food pay the full rate.

## Files: `sst-files/` (updated automatically)

    python -m taxengine.shared.sst_update TN

## Product taxability: `taxability.csv`

- Clothing and over-the-counter drugs are taxed; prescription drugs are exempt.
- Digital music, video and e-books are taxed, and so is software however it is delivered,
  including software as a service.
- Newspapers are treated as exempt; check with an adviser.

These rules were researched from the Tennessee Code and Department of Revenue guidance in
December 2026 and should be checked by the client or a tax adviser before going live.
