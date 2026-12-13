# Arkansas (AR)

Everything specific to Arkansas. It works like Ohio (see `taxengine/states/ohio/README.md`):
the rates come from the Streamlined Sales Tax (SST) rate and boundary files Arkansas posts
each quarter, read by the shared code in `taxengine/shared/`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (05), big city names, and how ZIP-only lookups work |
| `taxability.csv` | which product categories are taxed in Arkansas |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

Arkansas's sales tax is the 6.5% state rate plus county and city taxes. In Q1 2027 Little
Rock is 8.625%, Fayetteville 9.75%, Jonesboro 8.5%; rates run from 6.5% to 12.5%.

With a street address the engine finds the exact tax area: in a check of 2,000 random
Arkansas street ranges, all 2,000 got the right rate. A ZIP-only lookup uses the tax area
covering most of the ZIP (`zip_level=False`), because Arkansas's own ZIP-level records give
the lowest rate and usually leave out the city tax (all of Little Rock's 72201 would be
7.5% instead of 8.625%).

Arkansas's files are the largest so far (42 MB, about 850,000 street and ZIP+4 rows). They
load in about 2.5 seconds and take about 120 MB of memory, only when an Arkansas invoice
is first taxed.

## Groceries: the `reduced` rule

Since January 1, 2026 Arkansas charges no state tax on food, but city and county taxes
still apply, so groceries and unsweetened water pay the local rate only (Little Rock:
2.125%). Candy, soft drinks, dietary supplements and prepared food pay the full rate.

## Files: `sst-files/` (updated automatically)

    python -m taxengine.shared.sst_update AR

## Product taxability: `taxability.csv`

- Clothing and over-the-counter drugs are taxed (clothing is exempt only during the
  August sales tax holiday, which the engine doesn't model).
- Digital music, video and e-books are taxed; downloaded software and SaaS are not;
  software on a disc is.
- Newspapers are exempt; shipping is taxed in the share of taxed goods.

These rules were researched from the Arkansas Code and DFA guidance in December 2026 and
should be checked by the client or a tax adviser before going live.
