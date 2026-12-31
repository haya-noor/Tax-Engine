"""Texas (TX): 6.25% state tax (Tax Code 151.051) plus, for a remote seller that elects it,
the 1.75% single local use tax rate in place of each city's, county's and district's own
local tax (151.0595). See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState

# USPS gives Texas 733 (Austin's IRS ZIPs), 750 to 799 and 885 (El Paso); Texhoma (73949,
# 73960) and Farwell (88430) have Oklahoma and New Mexico prefixes but reach into Texas.
SETUP = FlatState("TX", "Texas", "0.0625", Path(__file__).resolve().parent,
                  zip_prefixes=("733", "885") + tuple(str(p) for p in range(750, 800)),
                  source="Tex. Tax Code 151.051", extra_zips=("73949", "73960", "88430"),
                  statewide_local=("0.0175", "Texas single local use tax rate"))
