# Maine (ME)

Maine's sales tax is 5.5% everywhere: there are no county or city sales taxes
(36 M.R.S. 1811). Maine is not a Streamlined Sales Tax member, so there are no rate
files: the rate is set in `__init__.py`, with the law it comes from, the same way as
[connecticut/](../connecticut/README.md).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, rate, and which ZIP codes are in it |
| `taxability.csv` | which product categories are taxed in Maine, and at what rate |

An address is in Maine when its ZIP starts with 039 or 04, or is 03579 (a New
Hampshire ZIP that reaches into Maine). Any other ZIP with `state="ME"` is refused as
unknown. The result's `source` is `state-rate`.

## Product taxability: `taxability.csv`

- Grocery staples and prescription medicines are exempt. Candy, soft drinks, bottled
  water, vitamins and supplements, and medicine sold without a prescription are taxed
  (36 M.R.S. 1752(3-B), 1760(3) and (5)).
- Prepared food is taxed at 8% (the `at 8%` rule; 36 M.R.S. 1811).
- Downloaded music, video, e-books and software are taxed; software used online
  with nothing transferred is a service and is not (36 M.R.S. 1752(9-E) and (17)).
- Newspapers and periodicals are taxed, and digital ones that can be downloaded.
  View-only online access is not taxed: tag it `nontaxable`.
- Shipping stated separately is not taxed.

Not covered: Maine's other rates, which are for lodging (9%), car rentals (10%),
adult-use cannabis (14%) and liquor in licensed establishments (8%).

These rules were researched from the Maine statutes and Maine Revenue Services
guidance in December 2026 and should be checked by the client or a tax adviser before
going live.
