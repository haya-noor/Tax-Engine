# Oklahoma (OK)

Everything specific to Oklahoma. It works like Ohio (see `taxengine/states/ohio/README.md`):
the rates come from the Streamlined Sales Tax (SST) rate and boundary files Oklahoma
posts each quarter, read by the shared code in `taxengine/shared/`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (40) and city names |
| `taxability.csv` | which product categories are taxed in Oklahoma |
| `sst-files/` | the quarter's rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

Oklahoma's sales tax is the 4.5% state rate plus county and city taxes. Rates run from
about 4.85% to 11.5%; Oklahoma City is 8.625%, Tulsa 8.517%.

Oklahoma's ZIP-level records give one combined local rate per ZIP that leaves the city
taxes out (Norman's 73069 record is the 0.125% county tax only). So a lookup with only a
ZIP uses the tax area that covers most of the ZIP (`zip_level=False`), and a street address
or ZIP+4 is placed exactly by the boundary file.

    python -m taxengine.shared.sst_update OK

## Product taxability: `taxability.csv`

From Oklahoma's SST taxability matrix and the Tax Commission's rules:

- Food has had no state tax since August 29, 2024 but pays the city and county taxes
  (68 O.S. 1357.11), and in Oklahoma that covers candy, soft drinks and bottled water too.
  These use the rate file's food rate (`reduced`). Dietary supplements and prepared food
  pay the full rate.
- Clothing is taxed; the August sales tax holiday (clothing and shoes under $100) is not
  applied, so tag those sales `nontaxable` during the holiday.
- Prescription drugs are exempt; medicine sold without a prescription is taxed.
- Digital music, video and e-books, and prewritten software delivered electronically, are
  exempt (OAC 710:65-19-156). Software on a disk is taxed; software as a service is not.
- Newspapers and periodicals are exempt (OAC 710:65-13-190).
- Shipping stated separately is not part of the sales price (68 O.S. 1352(12)), so it is
  not taxed.

These rules were researched in December 2026 and should be checked by the client or a tax
adviser before going live.
