# Kentucky (KY)

Kentucky's sales tax is 6% everywhere: there are no county or city sales taxes. Like
Indiana, the engine keeps only Kentucky's Streamlined Sales Tax (SST) rate file and
every Kentucky address gets the state rate (`flat=True` in `__init__.py`).

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (21), and that it has one rate |
| `taxability.csv` | which product categories are taxed in Kentucky |
| `sst-files/` | the rate file, kept current by `sst_update.py` |

Kentucky's latest posted rate file is from Q4 2012; it stays in effect until a new one
is posted. The monthly GitHub Action checks for one.

    python -m taxengine.shared.sst_update KY

## Product taxability: `taxability.csv`

- Food and unsweetened bottled water are exempt. Candy, soft drinks, dietary
  supplements and prepared food are taxed (KRS 139.485).
- Digital music, e-books and newspapers are taxed as "digital property", whether
  bought to keep, rented or streamed (KRS 139.010(12), 139.200(1)(b)). Video is not
  digital property: streaming video falls under Kentucky's separate tax on video
  programming, which this engine does not collect, so `digital_audio_visual_works` is
  not taxed.
- Prewritten software is taxed however it is delivered. Software as a service has been
  taxed since January 1, 2023, as a "prewritten computer software access service",
  with no business-use exemption (KRS 139.200(2)).
- Printed newspapers are taxed (103 KAR 27:140).
- Shipping is part of the sales price (KRS 139.010(18)), so it is taxed in the same
  share as the goods shipped.

These rules were researched from the Kentucky Revised Statutes and regulations in
December 2026 and should be checked by the client or a tax adviser before going live.
