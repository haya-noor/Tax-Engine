"""Mississippi (MS): a 7% use tax everywhere for sellers outside the state (Miss. Code
27-67-5), with groceries at 5% since July 1, 2025 (27-65-17). See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState

# 38326 has a Tennessee prefix but reaches into Mississippi.
SETUP = FlatState("MS", "Mississippi", "0.07", Path(__file__).resolve().parent,
                  zip_prefixes=tuple(str(p) for p in range(386, 398)), source="Miss. Code 27-67-5",
                  extra_zips=("38326",))
