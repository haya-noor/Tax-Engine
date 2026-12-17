# West Virginia (WV)

Everything specific to West Virginia. It works like Ohio (see `taxengine/states/ohio/README.md`):
the rates come from the Streamlined Sales Tax (SST) rate and boundary files West Virginia
posts each quarter, read by the shared code in `taxengine/shared/`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (54) and city names |
| `taxability.csv` | which product categories are taxed in West Virginia |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

West Virginia's sales tax is the 6% state rate plus a 1% city tax in about 100 cities
(Charleston, Huntington, Morgantown, Wheeling, Parkersburg, Martinsburg and more). There
are no county sales taxes, so every address is 6% or 7%.

West Virginia's ZIP-level records leave the city taxes out: Charleston's 25301 lies wholly
in the city, yet its record has no city. So a lookup with only a ZIP uses the tax area that
covers most of the ZIP (`zip_level=False`), and a street address or ZIP+4 in a ZIP that
crosses a city line is placed exactly by the boundary file.

    python -m taxengine.shared.sst_update WV

## Product taxability: `taxability.csv`

From West Virginia's SST taxability matrix (2026.0) and the statutes it cites:

- Food is exempt from state and city tax, and so are candy, bottled water and dietary
  supplements (W. Va. Code 11-15-3a). Soft drinks and prepared food are taxed.
- Prescription drugs are exempt; medicine sold without a prescription is taxed.
- Digital music, video and e-books are not taxed, and neither are online newspapers.
- Prewritten software is taxed however it is delivered, and the Tax Division treats
  software as a service as taxable too.
- Printed newspapers are taxed unless a route carrier delivers them
  (W. Va. Code 11-15-9(a)(10), 110 CSR 15-9.2.6); tag carrier-delivered papers `nontaxable`.
- Shipping is part of the sales price, so it is taxed in the same share as the goods it
  delivers.
- The yearly back-to-school holiday (early August, W. Va. Code 11-15-9s) exempts clothing
  up to $125 an item, school supplies up to $50, computers up to $500 and software up to
  $150 for four days. The engine does not apply it; tag those sales `nontaxable` during
  the holiday.

These rules were researched in December 2026 and should be checked by the client or a tax
adviser before going live.
