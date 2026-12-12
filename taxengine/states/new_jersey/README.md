# New Jersey (NJ)

New Jersey's sales tax is 6.625% everywhere. Like Indiana, the engine keeps only New
Jersey's Streamlined Sales Tax (SST) rate file and every New Jersey address gets the
state rate (`flat=True` in `__init__.py`).

New Jersey's reduced rates (3.3125% in Urban Enterprise Zones and Salem County) apply
only to sales by qualified sellers located there, not to where the customer is, so a
seller outside those areas always charges 6.625%. A seller in one of them should check
with a tax adviser.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (34), and that it has one rate |
| `taxability.csv` | which product categories are taxed in New Jersey |
| `sst-files/` | the rate file, kept current by `sst_update.py` |

New Jersey's latest posted rate file is from Q1 2018 (when the rate became 6.625%); it
stays in effect until a new one is posted. The monthly GitHub Action checks for one.

    python -m taxengine.shared.sst_update NJ

## Product taxability: `taxability.csv`

- Clothing and shoes are exempt (not fur or sports equipment).
- Groceries, unsweetened bottled water, dietary supplements and over-the-counter drugs
  are exempt; candy, soft drinks and prepared food are taxed.
- Downloaded music, video and e-books are taxed; streaming without a download is not,
  so tag streaming subscriptions `nontaxable`. Digital and printed newspapers are exempt.
- Prewritten software is taxed, downloads included (a business buyer can claim an
  exemption for software used only in its business). SaaS is not taxed (TB-72).
- Shipping is taxed in the share of taxed goods.

These rules were researched from the New Jersey Statutes and Division of Taxation
publications in December 2026 and should be checked by the client or a tax adviser
before going live.
