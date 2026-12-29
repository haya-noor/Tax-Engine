"""Massachusetts (MA): one 6.25% rate everywhere (G.L. c. 64H, s. 2), plus a 0.75% local
meals excise on restaurant meals in the cities and towns that adopt it (G.L. c. 64L,
s. 2). See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState
from ...shared.local_tax import LocalTax

HERE = Path(__file__).resolve().parent
MEALS_TAX_SOURCE = "https://dls-gw.dor.state.ma.us/reports/rdPage.aspx?rdReport=LocalOptions.Local_Options_Tax"

# 02861 has a Rhode Island prefix but reaches into Massachusetts.
SETUP = FlatState("MA", "Massachusetts", "0.0625", HERE,
                  zip_prefixes=("01", "020", "021", "022", "023", "024", "025", "026", "027", "055"),
                  source="G.L. c. 64H, s. 2", extra_zips=("02861",),
                  meals_tax=LocalTax(HERE, MEALS_TAX_SOURCE, label="local meals tax"))
