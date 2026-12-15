# Rhode Island (RI)

Rhode Island's sales tax is 7% everywhere: there are no county or city sales taxes. Like
Indiana, the engine keeps only Rhode Island's Streamlined Sales Tax (SST) rate file and
every Rhode Island address gets the state rate (`flat=True` in `__init__.py`).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (44), and that it has one rate |
| `taxability.csv` | which product categories are taxed in Rhode Island |
| `sst-files/` | the rate file, kept current by `sst_update.py` |

Rhode Island's latest posted rate file is from Q2 2019; it stays in effect until a new
one is posted. The monthly GitHub Action checks for one.

    python -m taxengine.shared.sst_update RI

## Product taxability: `taxability.csv`

- Clothing and shoes are exempt up to $250 an item: only the part of an item's price
  over $250 is taxed (R.I. Gen. Laws 44-18-30(27), 280-RICR-20-70-6). The rule is
  `above 250`. The price is per item after discounts, so a line of 2 coats at $300 is
  taxed on $100. Accessories (jewelry, handbags, watches) are not clothing: tag them
  `general`.
- Food and unsweetened bottled water are exempt. Candy, soft drinks, dietary
  supplements and prepared food are taxed (44-18-30(9)).
- Prescription drugs are exempt; medicine sold without a prescription is taxed
  (44-18-30(10)).
- Digital music, video and e-books are taxed, bought to keep, rented or streamed by
  subscription (44-18-7(16)). Digital newspapers are not a specified digital product,
  so they are not taxed.
- Prewritten software is taxed, downloads included, and so is software as a service
  ("vendor-hosted prewritten computer software", 44-18-7(15)), with no business-use
  exemption.
- Printed newspapers are exempt (44-18-30(2)); magazines are taxed: tag them `general`.
- Shipping is taxed in the same share as the goods shipped, by price (280-RICR-20-70-15).
  For clothing, only the part over $250 counts as taxed goods.

These rules were researched from the Rhode Island General Laws and Division of Taxation
regulations in December 2026 and should be checked by the client or a tax adviser before
going live.
