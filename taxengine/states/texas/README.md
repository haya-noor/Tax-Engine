# Texas (TX)

Texas's state tax is 6.25% (Tax Code 151.051), and cities, counties, transit authorities
and special districts add up to 2% more. A remote seller, one whose only Texas activity
is selling online, by phone or by catalog, can elect to collect a single local use tax
rate of 1.75% everywhere instead of each place's own local taxes (151.0595; Form 01-799
to the Comptroller). The engine charges that: 8% on every taxable sale in Texas, shown as
the state's 6.25% and the 1.75% single local use tax rate. Texas works like
[connecticut/](../connecticut/README.md), with that statewide local tax added
(`statewide_local` in `taxengine/shared/flat_state.py`).

**The business has to elect the single rate.** Without the election, a remote seller owes
the local taxes of each delivery address, which this folder doesn't look up. A seller
with a place of business in Texas, or a marketplace collecting for its sellers, can't use
the single rate. The Comptroller recomputes the rate before each calendar year and
publishes it in the Texas Register; it has been 1.75% since 2019, so check it each
January and change it in `__init__.py` if it moves.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: the rates, and which ZIP codes are in it |
| `taxability.csv` | which product categories are taxed in Texas |

An address is in Texas when its ZIP starts with 733, 750 to 799 or 885, or is 73949,
73960 (Texhoma) or 88430 (Farwell), which have other states' prefixes but reach into
Texas.

## Product taxability: `taxability.csv`

- Groceries, unflavored bottled water, dietary supplements, and prescription and
  nonprescription drugs are exempt. Candy, soft drinks and prepared food are taxed.
- Clothing is taxed (outside the August sales tax holiday, which isn't covered).
- Downloaded movies, music, e-books and software are taxed.
- SaaS is not taxed from January 11, 2027: the Comptroller's amended Rule 3.308 treats
  hosted software, cloud and AI services as hosted technology services, not taxable data
  processing. Before then SaaS was taxed on 80% of its price; the engine uses the new rule.
- News delivered electronically is an information service, taxed on 80% of its price (the
  `on 80%` rule; 20% is exempt under 151.351). Printed newspapers are exempt.
- Shipping is taxed with the goods, in the share of the taxed goods by price (Rule 3.303).

These rules were researched from the Comptroller's publications, rules and letter rulings
in December 2026 and should be checked by the client or a tax adviser before going live.
