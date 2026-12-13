# Utah (UT)

Everything specific to Utah. It works like Ohio (see `taxengine/states/ohio/README.md`): the
rates come from the Streamlined Sales Tax (SST) rate and boundary files Utah posts each
quarter, read by the shared code in `taxengine/shared/`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (49), big city names, and how ZIP-only lookups work |
| `taxability.csv` | which product categories are taxed in Utah |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

Utah's sales tax is the 4.85% state rate plus county, city and district taxes. In Q1 2027
Salt Lake City (84101) is 8.45% and Provo 7.45%; rates run from 6.35% to 10.05%.

As in Minnesota, Utah's boundary file has ZIP+4 ranges but no street ranges: with a 9-digit
ZIP the engine finds the exact tax area (2,000 of 2,000 random ZIP+4 ranges checked were
right), and a 5-digit ZIP uses the tax area covering most of the ZIP (`zip_level=False`),
because Utah's own ZIP-level records give the lowest rate and usually leave out city taxes.

## Groceries: the `reduced` rule

Grocery food is taxed at 3% everywhere (1.75% state plus local). The rate file puts the 3%
on the state's row, so an invoice shows one 3% state-level line. Utah's food definition
leaves out only alcohol, tobacco and prepared food, so candy, soft drinks and bottled water
get the 3% rate too. Dietary supplements are taxed at the full rate, since the Tax
Commission's guide doesn't list them as grocery food; check with an adviser.

## Files: `sst-files/` (updated automatically)

    python -m taxengine.shared.sst_update UT

## Product taxability: `taxability.csv`

- Clothing and over-the-counter drugs are taxed; prescription drugs are exempt.
- Digital music, video and e-books are taxed, subscriptions and streaming included.
- Prewritten software is taxed however it is delivered, and so is software as a service
  used in Utah (Publication 64).
- Newspapers are exempt (magazines are not); shipping listed separately on the invoice
  is not taxed.

These rules were researched from the Utah Code and Tax Commission publications in
December 2026 and should be checked by the client or a tax adviser before going live.
