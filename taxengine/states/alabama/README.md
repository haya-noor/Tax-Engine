# Alabama (AL)

Alabama's state tax is 4% (2% on groceries), and most cities and counties add their own,
so a sale costs 5% to over 11% by place. A remote seller, one with no physical presence in
Alabama, can instead join the Simplified Sellers Use Tax program (SSUT, Code of Ala. 1975
40-23-191 to 40-23-199) and collect a flat 8% on every sale into the state; the state
shares it out to the cities and counties. The engine charges that 8% everywhere, as one
line on the invoice. It works like [connecticut/](../connecticut/README.md)
(`taxengine/shared/flat_state.py`).

**The business has to join the program.** A seller applies to the Department of Revenue
through My Alabama Taxes. Without it, a remote seller with more than $250,000 of sales into
Alabama a year owes the state rate plus each city's and county's own rates, which this
folder doesn't look up. A seller with a store or other physical presence in Alabama can't
use the program. Marketplaces collect for their sellers.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: the rate, and which ZIP codes are in it |
| `taxability.csv` | which product categories are taxed in Alabama |

An address is in Alabama when its ZIP starts with 350 to 369, or is 30165 (Georgia) or
38852 (Mississippi), which reach into Alabama.

## Product taxability: `taxability.csv`

- Groceries are taxed at the full 8%: the state's lower food rate doesn't apply to the
  program. Candy, soft drinks, bottled water, supplements and prepared food are taxed.
- Prescription medicines are exempt (40-23-4.1); medicines sold without a prescription
  are taxed.
- Clothing is taxed (outside the July sales tax holiday, which isn't covered).
- Software is tangible property however it is delivered, so downloads are taxed (Rule
  810-6-1-.37), and the Department of Revenue treats downloaded movies, music and e-books
  the same way. SaaS, with nothing downloaded, is not taxed.
- Printed newspapers are exempt (Rule 810-6-1-.110); news delivered electronically is
  taxed as digital media.
- Shipping by common carrier or the Postal Service, billed separately, is not taxed
  (Rule 810-6-1-.178). A combined "shipping and handling" charge is taxed, which the
  engine doesn't tell apart.

These rules were researched from the Department of Revenue's rules and notices in January
2027 and should be checked by the client or a tax adviser before going live. The digital
media rules in particular come from the Department's position rather than a statute.
