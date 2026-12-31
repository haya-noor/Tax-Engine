# Mississippi (MS)

A seller with no place of business in Mississippi collects the state's **use tax**, 7%
everywhere (Miss. Code 27-67-5), so Mississippi works like
[connecticut/](../connecticut/README.md): one rate set in law, in `__init__.py`.
Jackson's 1% and Tupelo's 0.25% local taxes are sales taxes that sellers located in those
cities charge; a remote seller doesn't add them.

Groceries, meaning food or drink that could be bought with food stamps, are taxed at 5%
since July 1, 2025, by sales and use tax alike (27-65-17; DOR Notice 72-25-03). That is
the `at 5%` rule in `taxability.csv`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, rate, and which ZIP codes are in it |
| `taxability.csv` | which product categories are taxed in Mississippi |

An address is in Mississippi when its ZIP starts with 386 to 397, or is 38326, a
Tennessee-prefix ZIP that reaches into Mississippi. Any other ZIP with `state="MS"` is
refused as unknown. The result's `source` is `state-rate`.

## Product taxability: `taxability.csv`

- Groceries are 5%, and that includes candy, soft drinks and bottled water, which can be
  bought with food stamps. Vitamins with a supplement facts label and hot or prepared food
  are 7%.
- Prescription drugs are exempt; nonprescription drugs are taxed (27-65-111(h)).
- Clothing is taxed.
- Movies, music and e-books delivered electronically are taxed (27-65-26), and so is
  software whose code is delivered to the buyer. Software kept on a server outside
  Mississippi and used only online (SaaS) is not taxed (SB 2449, 2023); tag SaaS hosted in
  Mississippi `general`.
- Daily and weekly newspapers and magazine subscriptions are exempt (27-65-111(b)).
- Shipping billed with a taxed item is part of the sale, so it is taxed in the same share
  as the taxed goods.

Not covered: Mississippi's July sales tax holiday.

These rules were researched from the Mississippi Code and Department of Revenue notices in
December 2026 and should be checked by the client or a tax adviser before going live.
