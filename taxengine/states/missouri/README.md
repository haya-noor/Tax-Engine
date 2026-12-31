# Missouri (MO)

Everything specific to Missouri. Missouri is not a Streamlined Sales Tax (SST) member, but
its Department of Revenue posts rate and boundary files in the SST layout each quarter, so
it works like Kansas (see `taxengine/states/kansas/README.md`): the shared SST reader in
`taxengine/shared/` reads them.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (29) and city names |
| `taxability.csv` | which product categories are taxed in Missouri |
| `update_dor_files.py` | downloads the Department's files and builds `sst-files/` |
| `sst-files/` | the quarter's rates and tax areas |

## Where the rate comes from

Missouri's tax is the 4.225% state rate plus county taxes, city taxes and many special
districts (transportation development districts, community improvement districts,
ambulance and fire districts). A seller with no place of business in Missouri collects
the **use tax**, not the sales tax (RSMo 144.605, since 2023), and many places charge a
lower use tax than sales tax or none at all. The Department's rate file gives both: its
interstate rates are the use tax rates, and those are what the engine charges. So Kansas
City is 7.475% (4.225% state, 3.25% city use tax; Jackson County has no use tax), St. Louis
9.013%, and Springfield 6.35%.

The files are on [dor.mo.gov](https://dor.mo.gov/taxation/business/tax-types/sales-use/)
under Remote Seller:

    python -m taxengine.states.missouri.update_dor_files

builds the current quarter and the next one when it is posted. The script turns the
Department's spreadsheet and boundary file into the SST layout (the columns are in a
different order) and hands them to `taxengine/shared/sst_update.py`.

Missouri's ZIP-level records give the lowest rate in the ZIP, and most ZIPs cross a city or
district line (948 of 1,155), so a lookup with only a ZIP uses the tax area covering most
of the ZIP (`zip_level=False`). A street address is placed exactly by the boundary file;
an address the file doesn't list falls back to the ZIP.

## Product taxability: `taxability.csv`

From the Department's rules and tax matrices:

- Food that can be bought with food stamps pays a 1.225% state rate instead of 4.225%,
  plus the full local taxes (RSMo 144.014). That includes candy, soft drinks and bottled
  water. These use the rate file's food rate (`reduced`). Hot and prepared food pays the
  full rate.
- Vitamins and supplements with a supplement facts label are taxed at the full rate.
- Prescription drugs are exempt; medicine sold without a prescription is taxed.
- Clothing is taxed. Printed newspapers, magazines and books are taxed (12 CSR
  10-110.400).
- Anything delivered electronically is not taxed: downloads, e-books, downloaded software,
  SaaS and online publications. Software on a disk is taxed.
- A shipping charge the buyer must pay is part of the sale (12 CSR 10-103.600; letter
  ruling 8359), so it is taxed in the same share as the taxed goods.

Not covered: Missouri's August sales tax holiday.

These rules were researched from Department of Revenue sources in December 2026 and should
be checked by the client or a tax adviser before going live.
