"""Tennessee (TN): product rules and rates by address from Tennessee's Streamlined Sales
Tax (SST) rate and boundary files, with its single article rule. See README.md."""

from decimal import Decimal
from pathlib import Path

from ...shared.sst_state import SstState
from ...shared.tax_calculator import SingleArticleCap

# Local taxes apply only to the first $1,600 of each single article; a 2.75% state single
# article tax applies to the part from $1,600 to $3,200 (Tenn. Code 67-6-702, 67-6-202).
# Digital products, software as a service and delivery are taxed in full by local rates.
SINGLE_ARTICLE = SingleArticleCap(
    local_cap=Decimal("1600"), band_top=Decimal("3200"), band_rate=Decimal("0.0275"),
    uncapped=frozenset({"digital_audio_visual_works", "digital_audio_works", "digital_books",
                        "software_as_a_service", "software_as_a_service_business",
                        "software_as_a_service_personal", "delivery_charges"}))

# Cities by Census place code (47 + these numbers): in Tennessee a city's rate is its whole
# local tax, so the boundary file gives cities without their county.
CITY_NAMES = {"52006": "Nashville-Davidson", "48000": "City of Memphis", "40000": "City of Knoxville",
              "14000": "City of Chattanooga"}
SPECIAL_NAMES = {"91951": "Nashville transit"}      # the 0.5% surcharge for Nashville's transit plan, from 2025

# As in Wisconsin, a ZIP-only lookup uses the tax area covering most of the ZIP: Tennessee's
# ZIP-level records give the lowest rate in the ZIP.
SETUP = SstState("TN", "Tennessee", "47", Path(__file__).resolve().parent, single_article=SINGLE_ARTICLE,
                 zip_level=False, city_names=CITY_NAMES, special_names=SPECIAL_NAMES)
