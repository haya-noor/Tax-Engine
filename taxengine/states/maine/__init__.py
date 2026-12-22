"""Maine (ME): one 5.5% rate everywhere and no local sales taxes (36 M.R.S. 1811); prepared
food is taxed at 8%. See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState

# 03579 has a New Hampshire prefix but reaches into Maine.
SETUP = FlatState("ME", "Maine", "0.055", Path(__file__).resolve().parent, zip_prefixes=("039", "04"),
                  source="36 M.R.S. 1811", extra_zips=("03579",))
