# Alaska (AK)

Alaska has no state sales tax. About 110 cities and boroughs have their own, and those
that joined the Alaska Remote Seller Sales Tax Commission (57 members in January 2027) tax
sales that remote sellers deliver to them, at rates of 0% to 7.55%. They follow one
Remote Seller Sales Tax Code, but each sets its own rate, exemptions and tax cap. A remote
seller owes the tax once its sales into Alaska passed $100,000 in the current or previous
calendar year, and files one return with the commission for all its members. Anchorage,
Fairbanks and other places that aren't members don't tax remote sales.

Stripe Tax and Numeral work the same way: the rate of the place the customer is in, with
that place's exemptions (Stripe keeps a registration for each Alaska jurisdiction;
Numeral's API taxes only part of an amount where a cap applies), and both advise a full
street address in Alaska rather than a ZIP code alone.

| File | What it is |
|---|---|
| `__init__.py` | registers the state, and which commission item sets each product category |
| `address_rates.py` | finds the members that tax an address and builds its rates, exemptions and caps |
| `places.csv` | each member's rate (seasonal ones by month), level (borough or city) and the day collection starts |
| `caps.csv` | the part of a sale each member taxes, per item, per service and per sale |
| `zip_places.csv` | the members that tax each ZIP code and city, inside and outside city limits |
| `exemptions.csv` | the product categories each member exempts, with its code section |
| `place_ids.csv` | the commission lookup's id for each member (kept by hand; a new member needs a row) |
| `update_rates.py` | rebuilds the first four files from the commission: `python -m taxengine.states.alaska.update_rates` |
| `taxability.csv` | which product categories are taxed, most of them "by place" |

**Where the rates come from.** The commission posts its rate sheets every month
(https://arsstc.org/business-sellers/tax-rates/): each member's rate with the day remote
sellers start collecting it, the seasonal rates of Chignik, Craig, Seldovia, Ketchikan,
Pelican, Skagway and Sitka (higher in summer), each member's tax cap, and a sheet of the
ZIP codes each member taxes. Exemptions come from the commission's tax lookup
(https://alaska.ttr.services/, run for it by Avalara), which answers, for each member,
whether it taxes each kind of product, citing its code. The rate update workflow runs
`update_rates.py` with the other states. Each sheet holds the rates in effect on its day,
so merge its pull request soon after it opens.

**Which members tax an address.** A borough and a city inside it both tax (Homer 4.55%
plus the Kenai Peninsula Borough's 3%: 7.55%). For a street address, the engine asks the
commission's lookup, when web lookups are on (as in the Stripe webhook), which places the
address is in; the Code lets sellers rely on the commission's address database (section
250). Otherwise it goes by ZIP code and city from the ZIP sheet. A ZIP code and city the
sheet lists both inside and outside city limits (99603 Homer) get the inside rate, and a
ZIP code whose city the sheet doesn't list gets its highest rate, so the tax is never
under-collected by guessing. An Alaska ZIP code the sheet doesn't list has no member tax.

**Tax caps.** 26 members tax only the first part of a sale (the commission's Tax Cap
Guidance): per item (Homer taxes the first $500 of each item), per service, or per sale,
where the whole order counts (Homer again: at most $500 of an order). The engine caps each
member's layer on its own; an order's lines use up a cap per sale in turn, then shipping.
Shipping counts as one more item for a cap per item.

## Product taxability: `taxability.csv`

The Code taxes every sale of goods, digital goods and services delivered in a member
(https://arsstc.org/about/code/), and delivery charges are part of the sales price. So
everything is taxed unless a member exempts it. A rule of "by place" takes each member's
own exemptions from `exemptions.csv`; a borough and a city can differ (the Kenai
Peninsula Borough and Homer both exempt prescription drugs, Mountain Village doesn't).

- Prescription drugs are exempt in 48 members and taxed in the other 9: Mountain Village,
  Napaskiak, Nenana, Pelican, Scammon Bay, Toksook Bay and White Mountain have no
  exemption, and the lookup has no answer yet for Chignik and Wales.
- Medicines sold without a prescription are taxed, except in Houston.
- Groceries, candy, soft drinks and water are taxed, except in Juneau, which exempts
  "essential food" as the Food and Nutrition Act defines food (7 USC 2012(k)). The
  grocery exemptions of Homer, the Kenai Peninsula Borough (September to May), Haines,
  Excursion Inlet and Skagway are only for stores in the food stamp program or that sell
  mostly food, so the engine taxes groceries there; such a store should mark its food
  nontaxable. Supplements and prepared food are taxed.
- Newspapers are exempt in the 32 members that exempt their sales and subscriptions.
  Aniak, Dillingham and Nenana exempt only some (subscriptions, or carrier sales), so
  they are taxed there.
- Software, SaaS, digital goods, clothing and other goods are taxed everywhere. Elim's
  2014 exemption for orders delivered by mail gave way when it adopted the Code in 2025.
- Shipping is taxed with the taxed goods, in their share of the order.

`update_rates.py` prints each other limited or seasonal exemption it taxed, to check by
hand. These rules were researched from the commission's Code, rate sheets and tax lookup
in January 2027 and should be checked by the client or a tax adviser before going live.
