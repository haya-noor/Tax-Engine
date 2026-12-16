# Ohio (OH)

Everything specific to Ohio. The shared engine is in `taxengine/shared/`; the
code that reads Streamlined Sales Tax (SST) files is shared too
(`sst_files.py`, `sst_update.py`), so other SST states can reuse it.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (39), rules file, address resolver |
| (shared) `taxengine/shared/county_names.csv` | county names by FIPS code, for readable names on invoices |
| `taxability.csv` | which product categories are taxed in Ohio |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

Ohio's sales tax is the 5.75% state rate plus a county rate, plus a transit
authority rate where there is one. Cities don't add sales tax in Ohio. All of it
comes from the rate and boundary files Ohio publishes through SST each quarter:
https://www.streamlinedsalestax.org/for-states/rate-and-boundary-files
(format: https://thefinder.tax.ohio.gov/StreamlineSalesTaxWeb/Download/DownloadInstructions.aspx).

For an address the engine tries, in order:

1. the street range (`Addr_` file), when the ZIP crosses a county or transit line;
2. the ZIP+4 range (`Zip4_` file), when the ZIP has 9 digits and crosses a line;
3. the ZIP (`Zip5_` file): Ohio's own ZIP-level assignment from the boundary file.

About 840 of Ohio's 1,398 ZIPs sit in one tax area, so step 3 is exact for them.
For the 558 that cross a county or transit line, Ohio's ZIP-level assignment is
usually the lowest rate in the ZIP, so an invoice whose street can't be matched
may be taxed a little low. In a check of 2,000 real Ohio street ranges, 1,990 were
matched to the right tax area and 10 fell back to the ZIP; none got a wrong one.
The `SHARE` column in `Zip5_` says how much of the ZIP the assigned area covers. If none of
these knows the ZIP, the invoice gets an error rather than a rate from another
source. Invoices show up to three tax lines: State, County (e.g. Franklin County)
and Special district ("Transit authority 25000"; the file gives only the
authority's number). In Q4 2026 Columbus is 8.0%, Cleveland 8.0% and Cincinnati
7.8%; Ohio's rates run from 6.5% to 8.25%. The result's `source` says which step
was used (`sst-address`, `sst-zip4` or `sst-zip5`) and `rate_version` the quarter
(`sst-2026Q4`).

Ohio's own address web service (https://thefinder.tax.ohio.gov/webservice) needs
an API key, so it isn't used.

## Files: `sst-files/` (updated automatically)

    python -m taxengine.shared.sst_update OH

downloads the latest posted files for this quarter and the next, writes
`Rates_`, `Zip5_`, `Zip4_`, `Addr_` and `Source_` files per quarter (see
`taxengine/shared/sst_files.py`) and removes ended quarters. The `Zip5_`, `Zip4_` and
`Addr_` files are gzipped (`.csv.gz`), which makes them about 10 times smaller, to keep
the deployed app well under Vercel's 250 MB limit; read one with `zcat`. With files you
downloaded yourself:

    python -m taxengine.shared.sst_update OH --rates OHR2026Q4SEP17.csv --boundary OHB2026Q4SEP17.zip

A GitHub Action (`.github/workflows/update-rates.yml`) runs it on the 3rd of
every month and opens a pull request listing the rate changes. Until the folder
holds a quarter's files, the app doesn't offer Ohio.

## Product taxability: `taxability.csv`

Same columns as Washington's (see `taxengine/states/washington/README.md`).
Ohio is an SST member. Notable differences from Washington:

- Software as a service is taxed only for use in business (R.C. 5739.01(B)(3)(e)).
  Stripe's business-use SaaS codes are taxed and its personal-use codes are not;
  SaaS with no tag is taxed, so tax is never under-collected.
- Candy and unsweetened bottled water are food, so they are exempt; soft drinks
  and dietary supplements are taxed (R.C. 5739.01(CCC)).
- Prepared food sold to take away is exempt (R.C. 5739.02(B)(2)).
- Digital newspapers are not taxed; downloaded music, video and e-books are.

These rules were researched from the Ohio Revised Code in December 2026 and
should be checked by the client or a tax adviser before going live.

## Things to know

- The engine taxes at the customer's address (destination). That is right for a
  seller outside Ohio. A seller based in Ohio may have to use its own location's
  rate for some sales (R.C. 5739.033); check with a tax adviser.
- The rate file has separate intrastate and interstate rates; the engine uses
  the interstate rate. In Ohio they are the same.
- Ohio's return (UST-1) is filed per county; the monthly report's location code
  for Ohio is the county's FIPS number (e.g. 049 for Franklin):
  `python monthly_tax_report.py 2026-12 --state OH`.
