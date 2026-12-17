# Vermont (VT)

Everything specific to Vermont. It works like Ohio (see `taxengine/states/ohio/README.md`):
the rates come from the Streamlined Sales Tax (SST) rate and boundary files Vermont posts
each quarter, read by the shared code in `taxengine/shared/`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (50) and the names of the towns with a local tax |
| `taxability.csv` | which product categories are taxed in Vermont |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

Vermont's sales tax is the 6% state rate plus a 1% local option tax in about 40 towns and
cities (Burlington, South Burlington, Montpelier, Rutland, Brattleboro, Stowe and more).
There are no county sales taxes, so every address is 6% or 7%.

Vermont's ZIP+4 records leave the local taxes out: every ZIP+4 range in Burlington's
05401 is state-only, while nearly all of its street ranges are in the city. So a lookup
with only a ZIP uses the tax area that covers most of the ZIP's streets
(`zip4_has_local_taxes=False`, with `zip_level=False`), and a street address in a ZIP that
crosses a town line is placed exactly by the boundary file.

    python -m taxengine.shared.sst_update VT

## Product taxability: `taxability.csv`

From Vermont's SST taxability matrix (2026.0) and the statutes it cites:

- Clothing is exempt (32 V.S.A. 9741(45)).
- Food is exempt, and so are candy, bottled water and dietary supplements. Soft drinks are
  taxed.
- **Prepared food and restaurant meals are not under the sales tax.** Vermont taxes them
  under its separate 9% meals and rooms tax (10% with a local meals tax), which this engine
  does not collect.
- Prescription drugs and medicine sold without a prescription are both exempt.
- Digital music, video and e-books are taxed, whether bought to keep or rented.
- Prewritten software is taxed however it is delivered, and since July 1, 2024 software as
  a service is taxed too.
- Newspapers, printed or digital, are exempt (32 V.S.A. 9741(15)).
- Shipping is part of the sales price, so it is taxed in the same share as the goods it
  delivers.

These rules were researched in December 2026 and should be checked by the client or a tax
adviser before going live.
