"""District of Columbia (DC): one 6% rate, rising to 7% on October 1, 2027, and no
local taxes (D.C. Code 47-2002); meals and soft drinks have rates of their own. See
README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState

SETUP = FlatState("DC", "District of Columbia", "0.06", Path(__file__).resolve().parent,
                  zip_prefixes=("200", "202", "203", "204", "205", "569"),
                  source="D.C. Code 47-2002(a)", rate_changes=(("2027-10-01", "0.07"),))
