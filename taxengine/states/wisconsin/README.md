# Wisconsin (WI)

Everything specific to Wisconsin. It works like Ohio (see `taxengine/states/ohio/README.md`):
the rates come from the Streamlined Sales Tax (SST) rate and boundary files Wisconsin
posts each quarter, read by the shared code in `taxengine/shared/`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (55), Milwaukee's city tax, and how ZIP-only lookups work |
| `taxability.csv` | which product categories are taxed in Wisconsin |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

Wisconsin's sales tax is the 5% state rate plus a 0.5% county tax in most counties
(Milwaukee County 0.9%; a few counties, such as Waukesha, have none), plus the City of
Milwaukee's 2% tax since 2024. In Q1 2027 Milwaukee is 7.9%, Madison and Green Bay 5.5%,
Waukesha 5%.

With a street address, the engine finds the exact tax area: in a check of 2,000 random
Wisconsin street ranges, 1,999 got the right rate (the other fell back to the ZIP).

Unlike Ohio, Georgia and North Carolina, a ZIP-only lookup in a ZIP that crosses a tax
line uses the tax area covering most of the ZIP, not Wisconsin's own ZIP-level record
(`zip_level=False`). Wisconsin's ZIP-level records give the lowest rate in the ZIP and
often leave out the county or Milwaukee's city tax: they would tax all of downtown
Milwaukee (53202) at 5.9% instead of 7.9%, and Eau Claire (54701) at 5% instead of 5.5%.

## Files: `sst-files/` (updated automatically)

    python -m taxengine.shared.sst_update WI

The monthly GitHub Action (`.github/workflows/update-rates.yml`) runs it and opens a
pull request listing the rate changes.

## Product taxability: `taxability.csv`

- Groceries and unsweetened bottled water are exempt; candy, soft drinks, dietary
  supplements and prepared food are taxed.
- Downloaded or streamed music, video and e-books are taxed, subscriptions too.
  Newspapers are exempt in print or online.
- Prewritten software is taxed, downloads included; software used on the vendor's
  servers (SaaS) is not.
- Shipping is taxed in the share of taxed goods.

These rules were researched from the Wisconsin Statutes and Department of Revenue
guidance in December 2026 and should be checked by the client or a tax adviser before
going live.
