"""New York (NY): 4% state tax (Tax Law 1105) plus each county's or city's local tax,
including the 3/8% Metropolitan Commuter Transportation District tax around New York
City. Clothing and footwear under $110 an item pay no state tax and, in some places, no
local tax. See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState
from ...shared.local_tax import LocalTax

HERE = Path(__file__).resolve().parent
RATES_SOURCE = "https://www.tax.ny.gov/pdf/publications/sales/pub718.pdf"

# Each county's combined rate (state 4% included) from Publication 718 (2/25, effective
# March 1, 2025), its rate on clothing and footwear under $110 an item from Publication
# 718-C (the same dates; 0 where the county exempts them too), and its reporting code.
# New York City is its five counties. Cities in CITY_RATES have rates of their own.
COUNTY_RATES = {
    "Albany": ("0.08", "0.04", "0181"), "Allegany": ("0.085", "0.045", "0221"),
    "Broome": ("0.08", "0.04", "0321"), "Cattaraugus": ("0.08", "0.04", "0481"),
    "Cayuga": ("0.08", "0.04", "0511"), "Chautauqua": ("0.08", "0", "0651"),
    "Chemung": ("0.08", "0.04", "0711"), "Chenango": ("0.08", "0", "0861"),
    "Clinton": ("0.08", "0.04", "0921"), "Columbia": ("0.08", "0", "1021"),
    "Cortland": ("0.08", "0.04", "1131"), "Delaware": ("0.08", "0", "1221"),
    "Dutchess": ("0.08125", "0", "1311"), "Erie": ("0.0875", "0.0475", "1451"),
    "Essex": ("0.08", "0.04", "1521"), "Franklin": ("0.08", "0.04", "1621"),
    "Fulton": ("0.08", "0.04", "1791"), "Genesee": ("0.08", "0.04", "1811"),
    "Greene": ("0.08", "0", "1911"), "Hamilton": ("0.08", "0", "2011"),
    "Herkimer": ("0.0825", "0.0425", "2121"), "Jefferson": ("0.08", "0.04", "2221"),
    "Lewis": ("0.08", "0.04", "2321"), "Livingston": ("0.08", "0.04", "2411"),
    "Madison": ("0.08", "0.04", "2511"), "Monroe": ("0.08", "0", "2611"),
    "Montgomery": ("0.08", "0.04", "2781"), "Nassau": ("0.08625", "0.04625", "2811"),
    "New York City": ("0.08875", "0", "8081"), "Niagara": ("0.08", "0.04", "2911"),
    "Oneida": ("0.0875", "0.0475", "3010"), "Onondaga": ("0.08", "0.04", "3121"),
    "Ontario": ("0.075", "0.035", "3211"), "Orange": ("0.08125", "0.04125", "3321"),
    "Orleans": ("0.08", "0.04", "3481"), "Oswego": ("0.08", "0.04", "3501"),
    "Otsego": ("0.08", "0.04", "3621"), "Putnam": ("0.08375", "0", "3731"),
    "Rensselaer": ("0.08", "0.04", "3881"), "Rockland": ("0.08375", "0.04375", "3921"),
    "St. Lawrence": ("0.08", "0.04", "4091"), "Saratoga": ("0.07", "0.03", "4111"),
    "Schenectady": ("0.08", "0.04", "4241"), "Schoharie": ("0.08", "0.04", "4321"),
    "Schuyler": ("0.08", "0.04", "4411"), "Seneca": ("0.08", "0.04", "4511"),
    "Steuben": ("0.08", "0.04", "4691"), "Suffolk": ("0.0875", "0.0475", "4711"),
    "Sullivan": ("0.08", "0.04", "4821"), "Tioga": ("0.08", "0", "4921"),
    "Tompkins": ("0.08", "0.04", "5081"), "Ulster": ("0.08", "0.04", "5111"),
    "Warren": ("0.07", "0.03", "5281"), "Washington": ("0.07", "0.03", "5311"),
    "Wayne": ("0.08", "0.04", "5421"), "Westchester": ("0.08375", "0.04375", "5581"),
    "Wyoming": ("0.08", "0.04", "5621"), "Yates": ("0.08", "0.04", "5721"),
}
NEW_YORK_CITY = ("005", "047", "061", "081", "085")     # Bronx, Kings, New York, Queens, Richmond

# Cities with rates of their own, in place of their county's: (county, combined rate,
# clothing rate, reporting code), from the same publications.
CITY_RATES = {
    "Olean": ("Cattaraugus", "0.08", "0.04", "0441"), "Salamanca": ("Cattaraugus", "0.08", "0.04", "0431"),
    "Auburn": ("Cayuga", "0.08", "0.04", "0561"), "Norwich": ("Chenango", "0.08", "0.015", "0831"),
    "Gloversville": ("Fulton", "0.08", "0.04", "1741"), "Johnstown": ("Fulton", "0.08", "0.04", "1751"),
    "Oneida": ("Madison", "0.08", "0.04", "2541"), "Rome": ("Oneida", "0.0875", "0.0475", "3015"),
    "Utica": ("Oneida", "0.0875", "0.0475", "3018"), "Oswego": ("Oswego", "0.08", "0.04", "3561"),
    "Ogdensburg": ("St. Lawrence", "0.08", "0.04", "4012"),
    "Saratoga Springs": ("Saratoga", "0.07", "0.03", "4131"), "Ithaca": ("Tompkins", "0.08", "0.04", "5021"),
    "Glens Falls": ("Warren", "0.07", "0.03", "5211"), "Mount Vernon": ("Westchester", "0.08375", "0.04375", "5521"),
    "New Rochelle": ("Westchester", "0.08375", "0.04375", "6861"),
    "White Plains": ("Westchester", "0.08375", "0.04375", "6513"),
    "Yonkers": ("Westchester", "0.08875", "0.04875", "6511"),
}

# USPS gives New York 005 (Holtsville's IRS ZIPs) and 100 to 149; 06390, Fishers Island,
# has a Connecticut prefix but is in Suffolk County.
SETUP = FlatState("NY", "New York", "0.04", HERE, zip_prefixes=("005",) + tuple(str(p) for p in range(100, 150)),
                  source="N.Y. Tax Law 1105", extra_zips=("06390",), reduced_rate="0",
                  local_tax=LocalTax(HERE, RATES_SOURCE, rates="local_tax.csv", level="county",
                                     label="New York local tax"))
