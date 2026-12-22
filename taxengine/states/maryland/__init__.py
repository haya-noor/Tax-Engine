"""Maryland (MD): one 6% rate everywhere and no local sales taxes (Md. Code, Tax-General
11-104); software sold for business use is taxed at 3%. See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState

# 19973 has a Delaware prefix but reaches into Maryland.
SETUP = FlatState("MD", "Maryland", "0.06", Path(__file__).resolve().parent,
                  zip_prefixes=("206", "207", "208", "209", "21"),
                  source="Md. Code, Tax-General 11-104", extra_zips=("19973",))
