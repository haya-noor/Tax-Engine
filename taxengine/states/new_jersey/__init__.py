"""New Jersey (NJ): product rules, and the state rate from New Jersey's Streamlined Sales
Tax (SST) rate file. New Jersey has one rate everywhere and no local sales taxes (the
reduced rates in Urban Enterprise Zones and Salem County apply only to sellers located
there). See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

SETUP = SstState("NJ", "New Jersey", "34", Path(__file__).resolve().parent, flat=True)
