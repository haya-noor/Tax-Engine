# Florida (FL)

Florida's sales tax is 6% state tax (Fla. Stat. 212.05) plus the discretionary sales
surtax of the county the goods are delivered to, 0% to 2% (212.055), so 6% to 8% in all.
The surtax applies only to the first $5,000 of each item (212.054(2)(b)); the 6% applies to
the whole price, so an $8,000 TV in Miami pays $480 state tax and $50 surtax.

Each county's surtaxes are in `__init__.py` (`COUNTY_SURTAXES`), with the day each starts
and ends, as the Department of Revenue's
[DR-15DSS](https://www.floridarevenue.com/Forms_library/current/dr15dss_27.pdf) lists them.
A surtax counts from its first day to its last, so Broward's 0.25% starts on January 1,
2027 and stops after 2031 with no change to the code. Florida is not a Streamlined Sales
Tax member, so it works like [south_carolina/](../south_carolina/README.md).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, surtaxes, the $5,000 cap, and which ZIP codes are in it |
| `taxability.csv` | which product categories are taxed in Florida |
| `local_tax.csv` | each county's total surtax, with a row for each day it changes |
| `zip_towns.csv` | the counties each ZIP code reaches into, largest first |
| `update_local_tax.py` | rebuilds the two files above from the Census Bureau and `__init__.py` |

An address is in Florida when its ZIP starts with 32, 33, 341, 342, 344, 346, 347 or 349.
Any other ZIP with `state="FL"` is refused as unknown. The result's `source` is
`state-rate`.

## The county and the cap

Every city charges its county's surtax. The county comes from the address the same way as
in [pennsylvania/](../pennsylvania/README.md) (`taxengine/shared/local_tax.py`): the
county covering most of the ZIP. A PO box ZIP uses the rate every ZIP sharing its first
three digits has, or else the highest, 2%. The invoice shows the 6% as the state line and
the surtax as one line named for the county.

The $5,000 cap is Tennessee's single article rule with no state band
(`SingleArticleCap` in `taxengine/shared/tax_calculator.py`): it applies per unit, so two
$3,000 chairs pay the surtax on the full $6,000.

Rebuild `local_tax.csv` and `zip_towns.csv` with
`python -m taxengine.states.florida.update_local_tax` after changing `COUNTY_SURTAXES`.
Counties add and extend surtaxes from January 1, and the Department publishes a new
DR-15DSS each fall, so check it every year.

## Product taxability: `taxability.csv`

- Groceries are exempt, and so are dietary supplements and meal replacements, which
  Florida treats as food (Rule 12A-1.011). Candy and soft drinks are taxed. Plain bottled
  water is exempt; carbonated or flavored water is a soft drink.
- Prescription medicine and common household remedies (DR-46NT) are exempt (212.08(2)).
- Clothing is taxed. Prepared food is taxed.
- Anything delivered electronically is not taxed: downloads, e-books, downloaded software,
  SaaS and online newspaper subscriptions. Software on a disk is taxed.
- Newspaper and magazine subscriptions delivered by mail are exempt (Rule 12A-1.008);
  single copies are taxed, so tag those `general`.
- Shipping is taxed when the buyer can't avoid it (Rule 12A-1.045), in the same share as
  the taxed goods. A seller who lets buyers pick up can treat it as exempt.

Not covered: Florida's separate communications services tax on streaming, and its sales
tax holidays.

These rules were researched from the Florida Statutes and Department of Revenue rules in
December 2026 and should be checked by the client or a tax adviser before going live.
