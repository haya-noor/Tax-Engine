"""Stripe product tax codes (txcd_...) -> the engine's SST-based categories.

A business may already have tax codes on its Stripe products. When a product has
no "tax_category" metadata, its tax code decides the category. Codes not listed
here fall back to "general" (taxed), so the engine never under-collects by guessing.
See docs/product-categories.md for how categories are chosen.

Only codes checked against Stripe's list are here: https://docs.stripe.com/tax/tax-codes
Codes whose meaning is unclear (e.g. "Nutritional supplements", "Bottled water -
flavored", food bundles) are left out: they need "tax_category" metadata.
"""

from taxengine.shared.product_taxability import GENERAL

STRIPE_TAX_CODES = {
    "txcd_99999999": GENERAL,                           # General - Tangible Goods
    "txcd_00000000": "nontaxable",                      # Nontaxable
    "txcd_30011000": "clothing",                        # Clothing and Footwear
    # Accessories Connecticut taxes at 7.75% over $1,000 (briefcases are left out: not in its list).
    "txcd_30060001": "clothing_accessories",            # Purses and Handbags
    "txcd_30060015": "clothing_accessories",            # Luggage
    "txcd_30060013": "clothing_accessories",            # Umbrellas
    "txcd_30060101": "clothing_accessories",            # Wallets
    "txcd_30060016": "clothing_accessories",            # Watches
    "txcd_30060018": "clothing_accessories",            # Watches - Smart
    "txcd_30060007": "jewelry",                         # Jewelry
    "txcd_32020001": "prescription_drugs",              # Prescription Drugs
    "txcd_32020002": "over_the_counter_drugs",          # Drugs - Over the Counter
    "txcd_10302000": "digital_books",                   # Digital Books - downloaded, permanent rights
    "txcd_10401100": "digital_audio_works",             # Digital Audio Works
    "txcd_10402100": "digital_audio_visual_works",      # Digital Audio Visual Works
    "txcd_10202000": "prewritten_software_electronic",  # Downloadable Software - personal use
    "txcd_10202003": "prewritten_software_electronic",  # Downloadable Software - business use
    # SaaS: some states (e.g. Ohio) tax it only for business use, so the use is kept.
    "txcd_10103000": "software_as_a_service_personal",  # SaaS - personal use
    "txcd_10103001": "software_as_a_service_business",  # SaaS - business use
    "txcd_10103100": "software_as_a_service_personal",  # SaaS - electronic download - personal use
    "txcd_10103101": "software_as_a_service_business",  # SaaS - electronic download - business use
    # Food and drinks, by SST's definitions. Candy made with flour is food, not candy.
    "txcd_40040000": "food_and_food_ingredients",       # Food
    "txcd_40040004": "food_and_food_ingredients",       # Baby food
    "txcd_40070005": "food_and_food_ingredients",       # Snack foods
    "txcd_40090005": "food_and_food_ingredients",       # Infant formula
    "txcd_40100002": "food_and_food_ingredients",       # Candy and sweets - contains flour
    "txcd_41050006": "food_and_food_ingredients",       # Coffee beans and ground coffee
    "txcd_41050008": "food_and_food_ingredients",       # Tea leaves and tea bags
    "txcd_40060003": "prepared_food",                   # Prepared foods
    "txcd_40100001": "candy",                           # Candy and sweets
    "txcd_40090001": "dietary_supplements",             # Dietary supplements
    "txcd_41030001": "bottled_water",                   # Bottled water
    "txcd_41030002": "bottled_water",                   # Carbonated bottled water (unsweetened)
    "txcd_41040002": "soft_drinks",                     # Carbonated soft drinks
    "txcd_41040003": "soft_drinks",                     # Bottled tea - non-carbonated (sweetened)
    "txcd_41040005": "soft_drinks",                     # Bottled water - carbonated (sweetened)
    "txcd_41040008": "soft_drinks",                     # Soft drinks - non-carbonated
    **{code: "digital_newspapers" for code in (         # Digital Newspapers, every variant
        "txcd_10304000", "txcd_10304001", "txcd_10304002", "txcd_10304003",
        "txcd_10304100", "txcd_10304101", "txcd_10304102")},
}


def category_for_tax_code(tax_code):
    """'txcd_30011000' -> 'clothing'; None or an unlisted code -> 'general'."""
    if isinstance(tax_code, dict):      # an expanded tax_code object
        tax_code = tax_code.get("id")
    return STRIPE_TAX_CODES.get(tax_code or "", GENERAL)
