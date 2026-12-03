# Validation data

Official figures the engine is checked against by `tests/washington/test_official_rates.py`.

## `wa_dor_rates_2026q4.csv`

Combined sales tax rates for 34 Washington cities, copied from the Washington
Department of Revenue (DOR) local rate table for Q4 2026 (Oct 1 to Dec 31, 2026):
https://dor.wa.gov/taxes-rates/sales-use-tax-rates/local-sales-use-tax/local-sales-use-tax-rate-table

Each row also has DOR's location code and one ZIP code inside that city. The
test checks that DOR's quarterly rates file in `dor-files/` gives the same rate
for each location code.

DOR also publishes the full rate list and a ZIP+4 file:
https://dor.wa.gov/taxes-rates/sales-use-tax-rates/downloadable-database

## Collection schedules

DOR publishes a "Retail Sales Tax Collection Schedule" for each rate: a list of
price ranges and the tax due on each. The test copies rows from two of them and
checks the engine gives the same tax:

- 10.0%: https://dor.wa.gov/sites/default/files/2022-02/10.pdf
- 8.9%: https://dor.wa.gov/sites/default/files/2022-02/89.pdf

## ZIP-only lookups

A ZIP code can cross city lines. With only a ZIP, the engine uses the DOR
location covering most of that ZIP (the `Zip5_` files made by `dor_update.py`),
so a business near a city line can get the neighbouring city's rate. With a
street address, the engine asks DOR for the exact location instead (see
`taxengine/states/washington/address_rates.py`).
