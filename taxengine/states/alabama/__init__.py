"""Alabama (AL): the flat 8% Simplified Sellers Use Tax for remote sellers in the program,
in place of the state's 4% and each city's and county's own taxes (Code of Ala. 1975
40-23-193(a)). See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState

SETUP = FlatState("AL", "Alabama", "0.08", Path(__file__).resolve().parent,
                  zip_prefixes=tuple(str(p) for p in range(350, 370)),
                  source="Code of Ala. 1975 40-23-193(a)",
                  extra_zips=("30165", "38852"))    # Georgia and Mississippi ZIPs that reach into Alabama
