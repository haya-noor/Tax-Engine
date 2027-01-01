"""Idaho (ID): one 6% state rate (Idaho Code 63-3619). The resort cities' local option
taxes are run by each city, not by the State Tax Commission, so they are left out. See
README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState

SETUP = FlatState("ID", "Idaho", "0.06", Path(__file__).resolve().parent,
                  zip_prefixes=tuple(str(p) for p in range(832, 839)),
                  source="Idaho Code 63-3619",
                  # Montana, Wyoming, Nevada, Oregon and Washington ZIPs that reach into Idaho (Census ZCTAs)
                  extra_zips=("59847", "83120", "83127", "89832", "97910", "97913", "99033", "99128"),
                  other_zips=("83414",))    # Alta, Wyoming: an Idaho prefix, wholly in Wyoming
