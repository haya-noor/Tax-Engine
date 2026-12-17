# North Dakota (ND)

Everything specific to North Dakota. It works like Ohio (see `taxengine/states/ohio/README.md`):
the rates come from the Streamlined Sales Tax (SST) rate and boundary files North Dakota
posts each quarter, read by the shared code in `taxengine/shared/`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (38) and city names |
| `taxability.csv` | which product categories are taxed in North Dakota |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

North Dakota's sales tax is the 5% state rate plus city taxes (in most towns) and county
taxes (in some counties). Rates run from 5% to 8.75%; Fargo is 7.75% (5% + Cass County
0.5% + Fargo 2.25%).

North Dakota's ZIP-level records leave the city taxes out: Fargo's 58102 record is state
and county only. So a lookup with only a ZIP uses the tax area that covers most of the ZIP
(`zip_level=False`), and a ZIP+4 in a ZIP that crosses a city line is placed exactly by the
boundary file. North Dakota's boundary file has ZIP+4 ranges but no street ranges.

Many cities and counties cap their local tax on one purchase (Fargo at $50). The cap is a
refund the buyer claims from the state, so the seller still collects the full rate, and
so does the engine.

    python -m taxengine.shared.sst_update ND

## Product taxability: `taxability.csv`

From North Dakota's SST taxability matrix and the statutes it cites:

- Food and bottled water are exempt (NDCC 57-39.2-04.1). Candy, soft drinks, dietary
  supplements and prepared food are taxed.
- Clothing is taxed; there is no clothing exemption.
- Prescription drugs are exempt; medicine sold without a prescription is taxed.
- Digital music, video and e-books are exempt (NDCC 57-39.2-04(54)). Prewritten software
  is taxed however it is delivered.
- Software as a service is not taxed: the Tax Commissioner's computer guideline taxes
  software that is sold and transferred, and treats computer time as a nontaxable service.
- Newspapers, printed or online, are exempt.
- Shipping is part of the sales price, so it is taxed in the same share as the goods it
  delivers.

These rules were researched in December 2026 and should be checked by the client or a tax
adviser before going live.
