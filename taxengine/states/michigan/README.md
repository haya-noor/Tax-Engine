# Michigan (MI)

Michigan's sales tax is 6% everywhere: there are no county or city sales taxes. Like
Indiana, the engine keeps only Michigan's Streamlined Sales Tax (SST) rate file and
every Michigan address gets the state rate (`flat=True` in `__init__.py`).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (26), and that it has one rate |
| `taxability.csv` | which product categories are taxed in Michigan |
| `sst-files/` | the rate file, kept current by `sst_update.py` |

Michigan's latest posted rate file is from Q1 2023; it stays in effect until a new one
is posted. The monthly GitHub Action checks for one.

    python -m taxengine.shared.sst_update MI

## Product taxability: `taxability.csv`

- Food is exempt, and Michigan's definition of food leaves out only alcohol and
  tobacco, so candy, soft drinks, bottled water and dietary supplements are exempt too
  (MCL 205.54g). Prepared food is taxed.
- Digital music, video, e-books and newspapers are not taxed (RAB 2023-10).
- Prewritten software is taxed, downloads included. Software used only in a browser,
  with nothing installed, is not taxed; if the customer installs a client or app, tag
  the product `prewritten_software_electronic`.
- Printed newspapers and periodicals are exempt.
- Shipping is not taxed when it is listed separately on the invoice (since April 26,
  2023), which it always is on Stripe invoices.

These rules were researched from the Michigan Compiled Laws and Treasury guidance in
December 2026 and should be checked by the client or a tax adviser before going live.
