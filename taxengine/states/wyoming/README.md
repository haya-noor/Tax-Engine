# Wyoming (WY)

Everything specific to Wyoming. It works like Ohio (see `taxengine/states/ohio/README.md`):
the rates come from the Streamlined Sales Tax (SST) rate and boundary files Wyoming posts
each quarter, read by the shared code in `taxengine/shared/`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name and FIPS number (56) |
| `taxability.csv` | which product categories are taxed in Wyoming |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

Wyoming's sales tax is the 4% state rate plus county taxes of 0% to 3% (a general purpose
option tax and, in some counties, a specific purpose tax). There are no city sales taxes.
In Q1 2027 Casper is 5%, Sheridan 6%, Jackson 7%, and Cheyenne goes from 5% to 6% on
January 1, 2027 (the rate file has each rate's dates). Only 28 of Wyoming's 200 ZIPs
cross a county line.

    python -m taxengine.shared.sst_update WY

## Product taxability: `taxability.csv`

From Wyoming's SST taxability matrix (2026.0) and the statutes it cites:

- Food is exempt, and so are candy, soft drinks, bottled water and dietary supplements
  (W.S. 39-15-105(a)(vi)(E)). Prepared food is taxed.
- Prescription drugs are exempt; medicine sold without a prescription is taxed.
- Digital music, video and e-books are taxed when bought for permanent use; rentals and
  subscriptions are not, so tag those `nontaxable`.
- Prewritten software is taxed however it is delivered. Software as a service is not taxed.
- Newspapers are exempt (W.S. 39-15-105(a)(viii)(D)).
- Shipping listed separately on the invoice is not taxed, which it always is on Stripe
  invoices.

These rules were researched in December 2026 and should be checked by the client or a tax
adviser before going live.
