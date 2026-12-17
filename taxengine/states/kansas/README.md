# Kansas (KS)

Everything specific to Kansas. It works like Ohio (see `taxengine/states/ohio/README.md`):
the rates come from the Streamlined Sales Tax (SST) rate and boundary files Kansas posts
each quarter, read by the shared code in `taxengine/shared/`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (20) and city names |
| `taxability.csv` | which product categories are taxed in Kansas |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

Kansas's sales tax is the 6.5% state rate plus county taxes, city taxes, and in some
places a district tax (community improvement and transportation development districts,
shown as "District" and their number). Rates run from 6.5% to about 11.35%; Wichita is
7.5% (no city tax), Lawrence and Topeka 9.35%.

Kansas's ZIP-level records leave the city taxes out: Lawrence's 66044 record is state and
county only. So a lookup with only a ZIP uses the tax area that covers most of the ZIP
(`zip_level=False`), and a street address or ZIP+4 is placed exactly by the boundary file.

    python -m taxengine.shared.sst_update KS

## Product taxability: `taxability.csv`

From Kansas's SST taxability matrix and the Department of Revenue's fact sheets:

- Food has no state tax since January 2025 but pays the full local taxes, and in Kansas
  that covers candy, soft drinks, bottled water and dietary supplements too (K.S.A.
  79-3603d). These use the rate file's food rate (`reduced`). Prepared food pays the full
  rate.
- Clothing is taxed.
- Prescription drugs are exempt; medicine sold without a prescription is taxed.
- Digital music, video and e-books are not taxed. Prewritten software is taxed however it
  is delivered; software as a service and online subscriptions are not.
- Printed newspapers are taxed; online newspapers are not.
- Shipping has not been part of the sales price since July 2023 (K.S.A. 79-3602(ll)), so
  it is not taxed.

These rules were researched in December 2026 and should be checked by the client or a tax
adviser before going live.
