"""Vermont (VT): product rules and rates by address from Vermont's Streamlined Sales Tax
(SST) rate and boundary files. See README.md in this folder."""

from pathlib import Path

from ...shared.sst_state import SstState

# Towns and cities with Vermont's 1% local option sales tax, by Census county subdivision
# code (Essex Junction became a city in 2022, after the 2020 Census list).
CITY_NAMES = {"03175": "City of Barre", "10675": "City of Burlington", "24400": "City of Essex Junction",
              "46000": "City of Montpelier", "61225": "City of Rutland", "66175": "City of South Burlington",
              "61675": "City of St. Albans", "74650": "City of Vergennes", "85150": "City of Winooski",
              "05650": "Town of Berlin", "07750": "Town of Brandon", "07900": "Town of Brattleboro",
              "09025": "Town of Bristol", "14875": "Town of Colchester", "17875": "Town of Dover",
              "25375": "Town of Fair Haven", "32275": "Town of Hartford", "41275": "Town of Ludlow",
              "42850": "Town of Manchester", "43375": "Town of Marlboro", "44125": "Town of Mendon",
              "44350": "Town of Middlebury", "46675": "Town of Morristown", "55000": "Town of Peru",
              "56350": "Town of Pomfret", "61300": "Town of Rutland", "64300": "Town of Shelburne",
              "61750": "Town of St. Albans", "70525": "Town of Stowe", "70750": "Town of Stratton",
              "71725": "Town of Swanton", "75325": "Town of Waitsfield", "76975": "Town of Waterbury",
              "84475": "Town of Williston", "84700": "Town of Wilmington", "85075": "Town of Winhall",
              "85975": "Town of Woodstock"}

# Vermont's ZIP+4 records leave the local taxes out (every ZIP+4 range in Burlington's 05401
# is state-only, while nearly all its street ranges are in the city), so a lookup with only
# a ZIP uses the tax area that covers most of the ZIP's streets.
SETUP = SstState("VT", "Vermont", "50", Path(__file__).resolve().parent, city_names=CITY_NAMES,
                 zip_level=False, zip4_has_local_taxes=False)
