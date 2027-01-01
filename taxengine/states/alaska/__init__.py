"""Alaska (AK): no state sales tax, but the cities and boroughs of the Alaska Remote Seller
Sales Tax Commission tax sales delivered to them, each at its own rate, with its own
exemptions and caps (the commission's Remote Seller Sales Tax Code). See README.md."""

from pathlib import Path

from .address_rates import AlaskaResolver, CommissionLookup, PlaceRates

HERE = Path(__file__).resolve().parent
STATE = "AK"
NAME = "Alaska"
TAXABILITY_FILE = HERE / "taxability.csv"
# The commission's tax lookup (https://alaska.ttr.services/) answers these requests
LOOKUP_API = "https://alaska.atr.avalara.com/api/v1"

# The commission lookup's item that says whether a member taxes each product category
GOODS = "General Merchandise (Tangible Personal Property)"
DIGITAL = "Remote Sales"        # the Code's remote sales take in digital goods and services
CATEGORY_ITEMS = {
    "general": GOODS, "clothing": GOODS, "clothing_accessories": GOODS, "jewelry": GOODS,
    "dietary_supplements": GOODS, "prewritten_software": GOODS,
    "food_and_food_ingredients": "Grocery Food", "candy": "Grocery Food", "soft_drinks": "Grocery Food",
    "bottled_water": "Grocery Food",
    "prepared_food": "Prepared Food - grocery stores and restaurants",
    "prescription_drugs": "Drugs - prescription", "over_the_counter_drugs": "Drug - over the counter",
    "digital_audio_visual_works": DIGITAL, "digital_audio_works": DIGITAL, "digital_books": DIGITAL,
    "prewritten_software_electronic": DIGITAL, "software_as_a_service": DIGITAL,
    "software_as_a_service_business": DIGITAL, "software_as_a_service_personal": DIGITAL,
    "printed_newspapers": "Newspapers", "digital_newspapers": "Newspapers",
    "delivery_charges": "Shipping Charges - Separately Stated - Associated with a Sale of Taxable Items",
}
# Categories that are services, for members that cap each service on its own
SERVICES = frozenset({"software_as_a_service", "software_as_a_service_business", "software_as_a_service_personal"})

RATES = PlaceRates(HERE)


def address_resolver(use_web_lookup=False):
    """Rates by the commission's lookup for a street address when use_web_lookup, else by
    ZIP code and city from the commission's rate sheets."""
    return AlaskaResolver(RATES, CommissionLookup(LOOKUP_API) if use_web_lookup else None, SERVICES)


def rates_ready():
    return RATES.ready()
