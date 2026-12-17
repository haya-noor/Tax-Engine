# Iowa (IA)

Everything specific to Iowa. It works like Ohio (see `taxengine/states/ohio/README.md`):
the rates come from the Streamlined Sales Tax (SST) rate and boundary files Iowa posts
each quarter, read by the shared code in `taxengine/shared/`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (19) and local option tax names |
| `taxability.csv` | which product categories are taxed in Iowa |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

Iowa's sales tax is the 6% state rate plus a 1% local option sales tax in almost every
county and city, so every address is 6% or 7%. Iowa files the local option tax as one
district per county, numbered 98 plus the county's FIPS number; the invoice names it
"Polk County local option" and so on. A few cities (Ankeny, for one) have no local option
tax.

Iowa's ZIP-level records cover only a sliver of each ZIP (Iowa City's 52240 record covers
0.01% of it, outside the local option tax). So a lookup with only a ZIP uses the tax area
that covers most of the ZIP (`zip_level=False`), and a street address or ZIP+4 is placed
exactly by the boundary file.

    python -m taxengine.shared.sst_update IA

## Product taxability: `taxability.csv`

From Iowa's SST taxability matrix and the Department of Revenue's guidance:

- Food and bottled water are exempt (Iowa Code 423.3(57)). Candy, soft drinks, dietary
  supplements and prepared food are taxed.
- Clothing is taxed.
- Prescription drugs are exempt; medicine sold without a prescription is taxed.
- Digital music, video and e-books, prewritten software and software as a service are
  taxed when sold to end users, and exempt when a business buys them only for its own use
  (Iowa Code 423.3(104)). SaaS with no business or personal tag is taxed as for personal
  use, so tax is never under-collected.
- Printed newspapers are exempt (Iowa Code 423.3(55)); the exemption describes papers
  printed on newsprint, so online editions are taxed as digital products.
- Shipping stated separately is not part of the sales price (Iowa Code 423.1(51)(c)), so
  it is not taxed.

These rules were researched in December 2026 and should be checked by the client or a tax
adviser before going live.
