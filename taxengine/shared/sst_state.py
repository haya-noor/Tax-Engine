"""One Streamlined Sales Tax (SST) member state, set up from its code, name and FIPS number.

Every SST state reads the same files the same way (sst_files.py), so a state's
folder only needs its rules (taxability.csv), its files (sst-files/, made by
sst_update.py) and a two-line __init__.py:

    from pathlib import Path
    from ...shared.sst_state import SstState

    SETUP = SstState("GA", "Georgia", "13", Path(__file__).resolve().parent)

taxengine/states/__init__.py then registers SETUP like any other state.
"""

from pathlib import Path

from .county_names import county_names
from .sst_files import SstResolver


class SstState:
    """Has what taxengine/states/ expects of a state: STATE, NAME, TAXABILITY_FILE,
    address_resolver() and rates_ready(), plus what sst_update.py needs."""

    def __init__(self, code, name, fips, folder, special_label="District", special_names=None,
                 city_names=None, flat=False, zip_level=True, single_article=None, statewide=None,
                 zip4_has_local_taxes=True, replaces_state=()):
        folder = Path(folder)
        self.STATE = code
        self.NAME = name
        self.STATE_FIPS = fips
        self.TAXABILITY_FILE = folder / "taxability.csv"
        self.SST_DIR = folder / "sst-files"       # made by: python -m taxengine.shared.sst_update <code>
        self.COUNTY_NAMES = county_names(fips)
        self.special_label = special_label
        self.special_names = special_names or {}
        self.city_names = city_names or {}
        self.statewide = statewide     # Nevada: the statewide part of each county rate (see SstResolver)
        self.flat = flat        # one rate everywhere, no local taxes: only the rate file is needed
        # ZIP-only lookups in a ZIP that crosses a tax line: True uses the state's own
        # ZIP-level record (the lowest rate, as SST sets it); False the area covering most
        # of the ZIP, for states whose ZIP-level records leave out big local taxes.
        self.zip_level = zip_level
        # False when the state's ZIP+4 records leave local taxes out (Vermont): the area
        # covering most of a ZIP is then judged by its street ranges.
        self.zip4_has_local_taxes = zip4_has_local_taxes
        self.single_article = single_article       # SingleArticleCap (Tennessee), or None
        self.replaces_state = replaces_state       # district types taxed in place of the state (South Dakota)

    def address_resolver(self, use_web_lookup=False):     # noqa: ARG002  (SST files need no web lookup)
        """Rates from the files in sst-files/. The boundary files already place street
        addresses in ZIPs that cross a tax line, so no web lookup is needed."""
        return SstResolver(self.STATE, self.STATE_FIPS, self.SST_DIR, county_names=self.COUNTY_NAMES,
                           special_names=self.special_names, special_label=self.special_label,
                           city_names=self.city_names, flat=self.flat, state_name=self.NAME,
                           single_article=self.single_article, statewide=self.statewide,
                           replaces_state=self.replaces_state)

    def rates_ready(self):
        """True once sst-files/ holds a quarter's files; until then the app doesn't offer the state."""
        return self.address_resolver().has_files()

    def __repr__(self):
        return f"SstState({self.STATE!r}, {self.NAME!r})"
