"""Illinois (IL): product rules, and rates by street address from the Illinois Department
of Revenue's address rate file (taxengine/states/illinois/update_rates.py). A seller
outside Illinois collects the state's 6.25% and the local taxes of the place it ships to.
See README.md."""

from pathlib import Path

from .address_rates import AddressRates, IllinoisResolver

HERE = Path(__file__).resolve().parent
STATE = "IL"
NAME = "Illinois"
TAXABILITY_FILE = HERE / "taxability.csv"
RATES = AddressRates(HERE)


def address_resolver(use_web_lookup=False):     # noqa: ARG001  (the files are local)
    return IllinoisResolver(RATES)


def rates_ready():
    return RATES.ready()
