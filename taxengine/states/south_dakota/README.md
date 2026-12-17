# South Dakota (SD)

Everything specific to South Dakota. It works like Ohio (see `taxengine/states/ohio/README.md`):
the rates come from the Streamlined Sales Tax (SST) rate and boundary files South Dakota
posts each quarter, read by the shared code in `taxengine/shared/`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (46), city and tribe names |
| `taxability.csv` | which product categories are taxed in South Dakota |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

South Dakota's sales tax is the 4.2% state rate plus a city tax in most towns (usually 2%,
up to 3%). There are no county sales taxes, so rates run from 4.2% to 7.2%; Sioux Falls
and Rapid City are 6.2%.

On the Cheyenne River, Crow Creek, Oglala (Pine Ridge), Rosebud and Standing Rock
reservations, the tribes' tax collection agreements put a 4.2% tribal tax in place of the
state's 4.2% (the rate file lists it as district type 49). The engine leaves the state
layer out there (`replaces_state={"49"}`) and shows the tribe instead, plus any city tax,
as the Department of Revenue asks: no additional state tax on these sales
(https://dor.sd.gov/businesses/taxes/sales-use-tax/sales-of-products-or-service-within-indian-country/).

South Dakota's ZIP-level records include the city taxes, so ZIP-only lookups use them as
the other SST states do.

    python -m taxengine.shared.sst_update SD

## Product taxability: `taxability.csv`

From South Dakota's SST taxability matrix and the Department of Revenue's fact sheets.
South Dakota taxes almost everything:

- Food, candy, soft drinks, bottled water, supplements and prepared food are all taxed at
  the full rate.
- Clothing is taxed.
- Prescription drugs are exempt; medicine sold without a prescription is taxed.
- Digital music, video and e-books, prewritten software however it is delivered, and
  software as a service are taxed (SDCL 10-45-2.4 and 10-45-4: services are taxed unless
  the law exempts them).
- Newspapers, printed or online, are taxed.
- Shipping is part of the sales price, so it is taxed in the same share as the goods it
  delivers.

The municipal gross receipts tax (up to 1% more on lodging, alcohol, prepared food and
admissions in some cities) is not in the SST files, so the engine doesn't add it.

These rules were researched in December 2026 and should be checked by the client or a tax
adviser before going live.
