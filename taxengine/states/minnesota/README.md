# Minnesota (MN)

Everything specific to Minnesota. It works like Ohio (see `taxengine/states/ohio/README.md`):
the rates come from the Streamlined Sales Tax (SST) rate and boundary files Minnesota posts
each quarter, read by the shared code in `taxengine/shared/`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (27), names for big cities and districts, and how ZIP-only lookups work |
| `taxability.csv` | which product categories are taxed in Minnesota |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

Minnesota's sales tax is the 6.875% state rate plus county, city and special district
taxes, including the Twin Cities metro area's transportation (0.75%) and housing (0.25%)
taxes since October 2023. In Q1 2027 Minneapolis is 9.025%, St. Paul 9.875%, Rochester
8.125%, Duluth 8.875%; rates run from 6.875% to 9.875%.

Minnesota's boundary file has ZIP+4 ranges but no street ranges. With a 9-digit ZIP the
engine finds the exact tax area (2,000 of 2,000 random ZIP+4 ranges checked were right).
With a 5-digit ZIP it uses the tax area covering most of the ZIP (`zip_level=False`):
Minnesota's own ZIP-level records give the lowest rate in the ZIP and often leave out the
city tax (all of Rochester's 55901 would be 7.375% instead of 8.125%). So in the 417 ZIPs
that cross a tax line, an address on the minority side can be taxed a little high or low;
send the ZIP+4 when you have it.

## Files: `sst-files/` (updated automatically)

    python -m taxengine.shared.sst_update MN

## Product taxability: `taxability.csv`

- Clothing, groceries, bottled water and drugs (prescription and over-the-counter) are
  exempt; candy, soft drinks, dietary supplements and prepared food are taxed.
- Downloaded or streamed music, video and e-books are taxed; digital news is not.
- Prewritten software is taxed however it is delivered. Software only used on the
  vendor's servers (SaaS) is treated as not taxed: the law taxes a transfer of software,
  and the Department of Revenue has no rule on SaaS by name, so check with an adviser.
- Newspapers and regular publications are exempt; shipping is taxed in the share of
  taxed goods.

These rules were researched from the Minnesota Statutes and Department of Revenue guidance
in December 2026 and should be checked by the client or a tax adviser before going live.
