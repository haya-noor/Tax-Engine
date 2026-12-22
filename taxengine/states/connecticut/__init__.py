"""Connecticut (CT): one 6.35% rate everywhere and no local sales taxes (Conn. Gen. Stat.
12-408(1)); meals are taxed at 7.35%. See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState

# 06390 (Fishers Island) has a Connecticut prefix but is in New York.
SETUP = FlatState("CT", "Connecticut", "0.0635", Path(__file__).resolve().parent, zip_prefixes=("06",),
                  source="Conn. Gen. Stat. 12-408(1)", other_zips=("06390",))
