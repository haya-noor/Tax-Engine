"""Massachusetts (MA): one 6.25% rate everywhere and no local sales taxes on goods
(G.L. c. 64H, s. 2). See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState

# 02861 has a Rhode Island prefix but reaches into Massachusetts.
SETUP = FlatState("MA", "Massachusetts", "0.0625", Path(__file__).resolve().parent,
                  zip_prefixes=("01", "020", "021", "022", "023", "024", "025", "026", "027", "055"),
                  source="G.L. c. 64H, s. 2", extra_zips=("02861",))
