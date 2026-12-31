"""Virginia (VA): 4.3% state tax (Va. Code 58.1-603) and a 1% local tax in every county
and city (58.1-605), plus regional taxes in Northern Virginia, Hampton Roads, Central
Virginia and the Historic Triangle, and a 1% school tax in some localities. Groceries and
essential hygiene products are taxed at 1% everywhere (58.1-611.1). See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState
from ...shared.local_tax import LocalTax

HERE = Path(__file__).resolve().parent
RATES_SOURCE = "https://www.tax.virginia.gov/sales-and-use-tax"

LOCAL_RATE = "0.01"     # every county and city (Va. Code 58.1-605)

# Taxes on top of LOCAL_RATE: (rate, law, the counties and cities that charge it), as Virginia
# Tax lists them. A locality can be in more than one (James City County: Hampton Roads and
# the Historic Triangle). Census names: "Fairfax County" and "Fairfax city" are two places.
ADDITIONAL = {
    "Northern Virginia": ("0.007", "Va. Code 58.1-603.1", (
        "Alexandria city", "Arlington County", "Fairfax city", "Fairfax County", "Falls Church city",
        "Loudoun County", "Manassas city", "Manassas Park city", "Prince William County")),
    "Hampton Roads": ("0.007", "Va. Code 58.1-603.1", (
        "Chesapeake city", "Franklin city", "Hampton city", "Isle of Wight County", "James City County",
        "Newport News city", "Norfolk city", "Poquoson city", "Portsmouth city", "Southampton County",
        "Suffolk city", "Virginia Beach city", "Williamsburg city", "York County")),
    "Central Virginia": ("0.007", "Va. Code 58.1-603.1", (
        "Charles City County", "Chesterfield County", "Goochland County", "Hanover County", "Henrico County",
        "New Kent County", "Powhatan County", "Richmond city")),
    "Historic Triangle": ("0.01", "Va. Code 58.1-603.2", (
        "James City County", "Williamsburg city", "York County")),
    "School construction": ("0.01", "Va. Code 58.1-605.1", (
        "Charlotte County", "Danville city", "Gloucester County", "Halifax County", "Henry County",
        "Northampton County", "Patrick County", "Pittsylvania County")),
}

SETUP = FlatState("VA", "Virginia", "0.043", HERE,
                  zip_prefixes=("201", "22", "230", "231", "232", "233", "234", "235", "236", "237", "238", "239",
                                "240", "241", "242", "243", "244", "245", "246"),
                  source="Va. Code 58.1-603",
                  # 27048, 28675, 37642 and 37752 have a North Carolina or Tennessee prefix but reach into Virginia.
                  extra_zips=("27048", "28675", "37642", "37752"),
                  local_tax=LocalTax(HERE, RATES_SOURCE, rates="local_tax.csv", level="county",
                                     label="local sales tax"),
                  reduced_rate="0")       # groceries: LOCAL_RATE only (local_tax.csv)
