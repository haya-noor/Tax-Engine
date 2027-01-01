# Idaho (ID)

Idaho's sales tax is 6% everywhere (Idaho Code 63-3619). The engine charges that rate on
every taxable sale into the state, as one line on the invoice. It works like
[connecticut/](../connecticut/README.md) (`taxengine/shared/flat_state.py`).

A remote seller, one with no physical presence in Idaho, must collect once its sales into
Idaho pass $100,000 in the current or previous year. Marketplaces collect for their sellers.

**Resort city taxes are left out.** About 24 resort cities (Sun Valley, Ketchum, McCall,
Sandpoint and others) add a local option tax, often only on lodging, drinks and restaurant
food. Each city sets, collects and audits its own tax on its own return, not through the
State Tax Commission, which publishes no rates for them. A seller with a store or other
presence in one of those cities has to register with that city.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: the rate, and which ZIP codes are in it |
| `taxability.csv` | which product categories are taxed in Idaho |

An address is in Idaho when its ZIP starts with 832 to 838, or is one of the Montana,
Wyoming, Nevada, Oregon and Washington ZIPs that reach into Idaho (59847, 83120, 83127,
89832, 97910, 97913, 99033 and 99128). 83414 (Alta, Wyoming) has an Idaho prefix but lies
wholly in Wyoming.

## Product taxability: `taxability.csv`

- Groceries are taxed at the full 6%; Idaho gives residents an income tax credit instead.
  Candy, soft drinks, bottled water, supplements and prepared food are taxed.
- Drugs bought with a prescription are exempt (63-3622N); medicines sold without one are
  taxed.
- Clothing is taxed.
- Software is taxed only on a disc, drive or other medium left with the buyer. Software
  delivered electronically and SaaS are not taxed (63-3616(b), Rule 027).
- Downloaded movies, music and e-books the buyer keeps for good are taxed as tangible
  property; streams, rentals and subscriptions, news read online included, are not.
- Newspapers and magazines are taxed, by subscription too; only free-distribution
  newspapers are exempt (63-3622T).
- Shipping and handling to the buyer, billed separately, is not taxed.

These rules were researched from the State Tax Commission's guides in January 2027 and
should be checked by the client or a tax adviser before going live.
