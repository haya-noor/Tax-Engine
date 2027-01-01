"""One folder per state, for everything that is specific to that state.

A state folder's __init__.py sets STATE (the two-letter code), NAME (shown on the
app's settings page) and TAXABILITY_FILE. The folder holds:
- taxability.csv: which product categories are taxed there (required once we
  collect in that state; without it, general goods and shipping are taxed in full);
- optionally an address resolver: code that finds the exact rate for a street
  address from the state's own source, with its data files.

To add a state, make its folder and add it to STATES below. A Streamlined Sales Tax
(SST) state is one SstState line in its __init__.py (see ohio/ and
taxengine/shared/sst_state.py); a state with one rate set in statute and no local
taxes is one FlatState line (see connecticut/ and taxengine/shared/flat_state.py), with
a local tax by place where it has one (see pennsylvania/);
a state with its own source looks like washington/ or illinois/, and one whose cities and
boroughs each set their own product rules and tax caps like alaska/.
"""

from . import alabama, alaska, arizona, arkansas, california, connecticut, district_of_columbia, florida, georgia, hawaii, idaho, illinois, indiana, iowa, kansas, kentucky, maine, maryland, massachusetts, michigan, minnesota, mississippi, missouri, nebraska, nevada, new_jersey, new_mexico, new_york, north_carolina, north_dakota, ohio, oklahoma, pennsylvania, rhode_island, south_carolina, south_dakota, tennessee, texas, utah, vermont, virginia, washington, west_virginia, wisconsin, wyoming

# State code -> its setup: an object with STATE, NAME, TAXABILITY_FILE and optionally
# address_resolver(use_web_lookup) and rates_ready().
STATES = {s.STATE: s for s in (washington, illinois, ohio.SETUP, georgia.SETUP, north_carolina.SETUP, indiana.SETUP,
                               michigan.SETUP, new_jersey.SETUP, wisconsin.SETUP, minnesota.SETUP,
                               utah.SETUP, arkansas.SETUP, tennessee.SETUP, rhode_island.SETUP,
                               kentucky.SETUP, nevada.SETUP, wyoming.SETUP,
                               west_virginia.SETUP, vermont.SETUP, north_dakota.SETUP, south_dakota.SETUP, kansas.SETUP, oklahoma.SETUP, nebraska.SETUP, iowa.SETUP,
                               connecticut.SETUP, maine.SETUP, maryland.SETUP, massachusetts.SETUP,
                               district_of_columbia.SETUP, pennsylvania.SETUP, virginia.SETUP, south_carolina.SETUP, florida.SETUP, missouri.SETUP, mississippi.SETUP, new_york.SETUP, texas.SETUP,
                               california.SETUP, alabama.SETUP, arizona.SETUP, idaho.SETUP, hawaii.SETUP, new_mexico.SETUP, alaska)}


def taxability_files():
    """{state: path} for every state folder that has a taxability.csv."""
    return {code: s.TAXABILITY_FILE for code, s in STATES.items() if s.TAXABILITY_FILE.exists()}


def address_resolvers(use_web_lookup=False):
    """{state: resolver} for every state that can look up rates by street address."""
    return {code: s.address_resolver(use_web_lookup) for code, s in STATES.items()
            if hasattr(s, "address_resolver")}


def state_names():
    """{state: its name}, e.g. {"WA": "Washington"}, for every state folder."""
    return {code: s.NAME for code, s in STATES.items()}


def ready_states():
    """States the engine can tax today: a rule file, and its rate files when it needs its own
    (rates_ready() in the state's package). The app offers only these."""
    return sorted(code for code, s in STATES.items()
                  if s.TAXABILITY_FILE.exists() and getattr(s, "rates_ready", lambda: True)())
