# Connecticut (CT)

Connecticut's sales tax is 6.35% everywhere: there are no county or city sales taxes
(Conn. Gen. Stat. 12-408(1)). Connecticut is not a Streamlined Sales Tax member, so
there are no rate files to download: the rate is set in `__init__.py`, with the law it
comes from, and changes only when the law does.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, rate, and which ZIP codes are in it |
| `taxability.csv` | which product categories are taxed in Connecticut, and at what rate |

An address is in Connecticut when its ZIP starts with 06, except 06390 (Fishers
Island, New York). Any other ZIP with `state="CT"` is refused as unknown. Invoices
show one line, "State sales tax 6.35%". The result's `source` is `state-rate`.

## Product taxability: `taxability.csv`

- Groceries, bottled water, prescription and nonprescription medicines, vitamins and
  dietary supplements are exempt. Candy and soft drinks are taxed (Conn. Gen. Stat.
  12-412(13), (4) and (120)).
- Meals (`prepared_food`) are taxed at 7.35% (the `at 7.35%` rule).
- Luxury goods are taxed at 7.75% on the whole price, not just the part over the limit
  (Conn. Gen. Stat. 12-408(1)(H)). That covers clothing and shoes (`clothing`), and
  handbags, luggage, umbrellas, wallets and watches (`clothing_accessories`), over
  $1,000 an item, and jewelry (`jewelry`) over $5,000. That's the `at 7.75% over 1000`
  rule: a $1,200 coat pays $93.00, and a $900 coat pays 6.35%.
- Downloaded music, video and e-books, and software for personal use, downloaded or
  used online, are taxed at 6.35% (SN 2019(8)). Software that a business buys for
  business use is taxed at 1%: tag it `software_as_a_service_business`.
- Newspapers are exempt, printed or online (Conn. Gen. Stat. 12-412(114)).
- Shipping is taxed in the same share as the goods it ships (Conn. Gen. Stat.
  12-407(a)(9)(A)(iii)).

Not covered: the 7.75% rate on motor vehicles over $50,000, which aren't sold on Stripe
invoices.

These rules were researched from the Connecticut statutes and Department of Revenue
Services publications in December 2026 and should be checked by the client or a tax
adviser before going live.
