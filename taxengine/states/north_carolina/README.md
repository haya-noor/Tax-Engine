# North Carolina (NC)

Everything specific to North Carolina. It works exactly like Ohio and Georgia (see
`taxengine/states/ohio/README.md`): the rates come from the Streamlined Sales Tax (SST)
rate and boundary files North Carolina posts, read by the shared code in
`taxengine/shared/` (`sst_files.py`, `sst_update.py`, `sst_state.py`).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (37), and names for the transit taxes |
| `taxability.csv` | which product categories are taxed in North Carolina |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

North Carolina's sales tax is the 4.75% state rate plus a county rate of 2% or 2.25%,
plus a 0.5% transit tax in Durham, Mecklenburg, Orange and Wake counties and, from
July 1, 2026, Mecklenburg's 1% transportation tax. Cities don't add sales tax. In Q1
2027 Charlotte is 8.25%, Raleigh 7.25%, Durham 7.5%, Greensboro 6.75%; rates run from
6.75% to 8.25%.

North Carolina posts a new file only when something changes: when this state was
added (December 2026) its latest rate file was for Q3 2026 and its latest boundary
file for Q1 2027. `sst_update.py` pairs the latest of each, so both are used.

As in Georgia, a ZIP-only lookup uses the state's ZIP-level assignment (the lowest
rate in the ZIP), so send the street address whenever you have it. 786 of North
Carolina's 1,079 ZIPs sit in one tax area. In a check of 2,000 random street ranges,
1,999 got the right rate; the other was a rural-route address ("RR 1") that fell back
to the ZIP.

## Groceries: the `reduced` rule

Food for home consumption is exempt from the state tax but taxed at a flat 2% local
rate everywhere (G.S. 105-164.13B). The rate file puts that 2% on the state's row, so
an invoice shows it as one 2% state-level line. Unlike Georgia, candy, soft drinks,
dietary supplements and prepared food are not food in North Carolina, so they are fully
taxed; unsweetened bottled water is food.

## Files: `sst-files/` (updated automatically)

    python -m taxengine.shared.sst_update NC

The GitHub Action (`.github/workflows/update-rates.yml`) runs it on the 3rd of every
month and opens a pull request listing the rate changes.

## Product taxability: `taxability.csv`

Notable rules:

- Downloaded music, video, e-books and digital newspapers and magazines are taxed
  whether bought to keep or by subscription ("certain digital property").
- Prewritten software is taxed however it is delivered, including downloads.
- Software as a service is not taxed (NCDOR private letter ruling SUPLR 2018-0005;
  a letter ruling binds only the business that asked, so check this with an adviser).
- Printed newspapers have been taxed since 2014.

These rules were researched from the North Carolina General Statutes and Department of
Revenue guidance in December 2026 and should be checked by the client or a tax adviser
before going live.
