# Nevada (NV)

Everything specific to Nevada. It works like Ohio (see `taxengine/states/ohio/README.md`):
the rates come from the Streamlined Sales Tax (SST) rate and boundary files Nevada posts,
read by the shared code in `taxengine/shared/`.

| File | What it is |
|---|---|
| `__init__.py` | registers the state: code, name, FIPS number (32) and the statewide rate |
| `taxability.csv` | which product categories are taxed in Nevada |
| `sst-files/` | the rates and tax areas, kept current by `sst_update.py` |

## Where the rate comes from

Nevada's sales tax is set by county, from 6.85% to 8.375%: Las Vegas (Clark County)
8.375%, Reno (Washoe) 8.265%, Carson City 7.6%, Elko 7.1%. There are no city taxes.

Nevada's rate file gives the state 0% and each county its whole rate. 6.85% of every
county's rate is the statewide minimum (the 4.6% state rate plus the local school support
and city-county relief taxes every county levies), so `statewide=Decimal("0.0685")` in
`__init__.py` shows that part as Nevada's on invoices and the rest as the county's
("NV 6.85%" and "Clark County 1.525%"). The total is the same either way.

The latest posted files are from Q4 2025; they stay in effect until Nevada posts new ones.
Only 15 of Nevada's 437 ZIPs cross a county line.

    python -m taxengine.shared.sst_update NV

## Product taxability: `taxability.csv`

From Nevada's SST taxability matrix (2026.1) and the Department of Taxation's FAQ:

- Food is exempt, and so are candy, soft drinks and bottled water unless prepared for
  immediate consumption (NRS 372.284). Dietary supplements and prepared food are taxed.
- Prescription drugs are exempt; medicine sold without a prescription is taxed.
- Anything delivered electronically is not taxed: downloaded software, music, video,
  e-books and digital newspapers. Software on a disk is taxed. SaaS is not taxed.
- Newspapers issued at least weekly are exempt (NRS 372.315).
- Shipping listed separately on the invoice is not taxed. Handling and packing charges
  are taxed, so put them on their own invoice line as `general`.

These rules were researched in December 2026 and should be checked by the client or a tax
adviser before going live.
