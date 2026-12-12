"""Michigan (MI): product rules, and the state rate from Michigan's Streamlined Sales Tax
(SST) rate file. Michigan has one rate everywhere and no local sales taxes. See README.md."""

from pathlib import Path

from ...shared.sst_state import SstState

SETUP = SstState("MI", "Michigan", "26", Path(__file__).resolve().parent, flat=True)
