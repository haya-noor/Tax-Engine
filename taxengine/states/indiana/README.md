# Indiana (IN)

Indiana's sales tax is 7% everywhere: there are no county or city sales taxes. So the
engine keeps only Indiana's Streamlined Sales Tax (SST) rate file, not the boundary
file, and every Indiana address gets the state rate (`flat=True` in `__init__.py`).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (18), and that it has one rate |
| `taxability.csv` | which product categories are taxed in Indiana |
| `sst-files/` | the rate file, kept current by `sst_update.py` |

Indiana posts a new rate file only when its rate changes. The latest is from Q4 2008
(when the rate became 7%), and it stays in effect until a new one is posted. The
monthly GitHub Action (`.github/workflows/update-rates.yml`) checks for one.

    python -m taxengine.shared.sst_update IN

Invoices show one line, "State sales tax 7%". The result's `source` is `sst-state`.

## Product taxability: `taxability.csv`

- Groceries and unsweetened bottled water are exempt. Candy, soft drinks, dietary
  supplements and prepared food are taxed (IC 6-2.5-5-20).
- Downloaded music, video and e-books are taxed when bought to keep; subscriptions
  are not, so tag those `nontaxable` (IC 6-2.5-4-16.4). Digital newspapers are not taxed.
- Prewritten software is taxed, downloaded too; software as a service is not
  (IC 6-2.5-4-16.7).
- Printed newspapers are exempt (IC 6-2.5-5-17).

These rules were researched from the Indiana Code and Department of Revenue bulletins
in December 2026 and should be checked by the client or a tax adviser before going live.
