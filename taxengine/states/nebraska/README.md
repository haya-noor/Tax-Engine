# Nebraska (NE)

Everything specific to Nebraska. It works like Ohio (see `taxengine/states/ohio/README.md`):
the rates come from the Streamlined Sales Tax (SST) rate and boundary files Nebraska posts
each quarter, read by the shared code in `taxengine/shared/`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (31) and city names |
| `taxability.csv` | which product categories are taxed in Nebraska |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

Nebraska's sales tax is the 5.5% state rate plus city taxes of up to 2% and, in Dakota
County, a 0.5% county tax. Rates run from 5.5% to 7.5%; Omaha is 7%, Lincoln 7.25%.

Nebraska's ZIP-level records often name a city that is not in the ZIP (Papillion's 68046
record names Grand Island's code). So a lookup with only a ZIP uses the tax area that
covers most of the ZIP (`zip_level=False`), and a street address or ZIP+4 is placed
exactly by the boundary file. Some of its one-address street records carry the wrong
odd/even flag (301 Main St marked even); the shared reader ignores the flag on one-address
records.

The rate file also lists Good Life districts (development districts, at the 5.5% state
rate), but the boundary file places no address in them, so they never apply.

    python -m taxengine.shared.sst_update NE

## Product taxability: `taxability.csv`

From Nebraska's SST taxability matrix and the Department of Revenue's guides:

- Food is exempt, and in Nebraska that covers candy, soft drinks and bottled water too
  (Reg-1-087). Dietary supplements and prepared food are taxed.
- Clothing is taxed.
- Prescription drugs are exempt; medicine sold without a prescription is taxed.
- Digital music, video and e-books are taxed, and prewritten software however it is
  delivered. Software as a service (cloud computing) is not.
- Newspapers are exempt (Reg-1-054).
- Shipping is part of the sales price, so it is taxed in the same share as the goods it
  delivers.

These rules were researched in December 2026 and should be checked by the client or a tax
adviser before going live.
