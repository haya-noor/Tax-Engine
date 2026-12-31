# Illinois (IL)

Since January 1, 2025 a seller outside Illinois collects the tax of the place it ships to:
the state's 6.25% plus the county, city, transit district and business district taxes
there (the Leveling the Playing Field Act). The Illinois Department of Revenue posts every
mailing address in the state with its rates twice a year, for January 1 and July 1, and
the engine charges those.

| File | What it is |
|---|---|
| `__init__.py` | registers the state |
| `address_rates.py` | finds an address's rates in the three files below |
| `update_rates.py` | makes the three files from the Department's address file |
| `locations.csv` | each location (a city's part of a county, or a county's unincorporated part) and business district, with its three total rates |
| `zip_cities.csv` | the rates most addresses in each ZIP and city have |
| `streets.csv.gz` | the streets, or runs of house numbers on one side of a street, whose rates differ from those |
| `taxability.csv` | which product categories are taxed in Illinois |

## Rates

Each address has three rates, all with local taxes on them:

- the general rate, for most goods (10.5% in Chicago from January 2027);
- the grocery rate, the `reduced` rule: groceries pay no state tax since January 1, 2026,
  only the 1% local grocery tax where a city or county has one and the transit districts'
  taxes on groceries;
- the drug rate, the `drugs` rule: 1% state plus local taxes, for prescription and
  nonprescription drugs and medical appliances.

The Department's file has 94 million addresses, so `update_rates.py` keeps only what is
needed to give each one its rates: the rates most addresses in each ZIP and city have, and
the streets and house number runs that differ (290,000 rows, 1.6 MB). An address gets the
rates of its street or house number run, else those of its ZIP and city, else of its
city's largest ZIP, else of its ZIP's largest city. Checked against 30,000 addresses from
the file, 99.95% get exactly the file's rate; the rest are PO boxes and streets whose name
is written in a way the parser reads differently. A street name has to be written as the
post office writes it (the usual abbreviations, such as "St" or "Street", are fine; "2nd
St" is not "Second St").

The Department says to charge an address missing from its file the lowest rate of its ZIP
and city. The engine uses the rate most of the ZIP and city have instead, because the
lowest is often a stray address: in Antioch (60002) it is an address coded to Clay County,
300 miles away.

Run `python -m taxengine.states.illinois.update_rates` after each January 1 and July 1
file is posted (the monthly Action does it, and does nothing until a new one is). The
files hold one period's rates, used as soon as they are merged, so merge the update on
the day the new rates start.

## Product taxability: `taxability.csv`

- Groceries, bottled water, and vitamins whose labels make no medical claim are at the
  grocery rate. Candy, soft drinks and prepared food are general merchandise.
- Prescription and nonprescription drugs are at the drug rate; grooming and hygiene
  products are general merchandise.
- Clothing is taxed.
- Canned software is taxed however it is delivered (86 Ill. Adm. Code 130.1935); software
  used only online is not. Downloaded movies, music, books, newspapers and magazines are
  intangibles and not taxed (130.2105), and printed newspapers and magazines are exempt.
- Shipping the buyer can't avoid is part of the sale (130.415), and follows most of the
  goods by price: exempt when the exempt goods cost more than the taxed ones, else taxed in
  full at the rate of the goods that cost the most. That is the `majority` rule.

Not covered: Chicago's own taxes that are not sales taxes (its lease tax on cloud software
and its amusement tax on streaming), and the use tax a buyer owes on purchases from a
seller who didn't collect.

These rules were researched from the Illinois Department of Revenue's publications and the
Illinois Administrative Code in December 2026 and should be checked by the client or a tax
adviser before going live.
