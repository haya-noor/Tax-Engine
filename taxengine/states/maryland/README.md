# Maryland (MD)

Maryland's sales tax is 6% everywhere: there are no county or city sales taxes
(Md. Code, Tax-General 11-104). Maryland is not a Streamlined Sales Tax member, so
there are no rate files: the rate is set in `__init__.py`, with the law it comes from,
the same way as [connecticut/](../connecticut/README.md).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, rate, and which ZIP codes are in it |
| `taxability.csv` | which product categories are taxed in Maryland, and at what rate |

An address is in Maryland when its ZIP starts with 206 to 209 or 21, or is 19973 (a
Delaware ZIP that reaches into Maryland). Any other ZIP with `state="MD"` is refused as
unknown. The result's `source` is `state-rate`.

## Product taxability: `taxability.csv`

- Grocery food, still bottled water, vitamins and supplements, and medicine (with or
  without a prescription) are exempt. Candy, soft drinks and prepared food are taxed (Tax-General 11-206, 11-211).
- Downloads (music, video, e-books, software, digital newspapers) are digital products
  and are taxed (Tax-General 11-101(c-4)).
- SaaS is taxed at 3% when it is bought for business use (the `at 3%` rule on
  `software_as_a_service_business`, from July 1, 2025, Technical Bulletin 56) and at 6%
  otherwise. When the use isn't known, the higher rate applies.
- Printed newspapers sold for a charge are taxed; only free ones are exempt.
- Shipping stated separately is not taxed.

To check with an adviser: no Comptroller ruling names vitamins and supplements. They are
exempt here as food under Tax-General 11-206, the way TaxJar and Numeral treat them.

Not covered: the 3% rate on the other technology services from July 2025 (data
processing, IT services and so on), and Maryland's other rates, which are for alcohol
(9%), car rentals (11%) and cannabis.

These rules were researched from the Maryland Code, COMAR and Comptroller guidance in
December 2026 and should be checked by the client or a tax adviser before going live.
