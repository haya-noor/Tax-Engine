"""South Carolina (SC): 6% state tax (S.C. Code 12-36-910) plus each county's local taxes,
0% to 3%, and Myrtle Beach's 1% tourism tax. Unprepared food pays no state tax but most
county taxes still apply (12-36-2120(75)). See README.md."""

from pathlib import Path

from ...shared.flat_state import FlatState
from ...shared.local_tax import LocalTax

HERE = Path(__file__).resolve().parent
RATES_SOURCE = "https://dor.sc.gov/tax-index/sales-and-use/Sales%20Notices/ST575.pdf"

# Each county's local taxes as SCDOR's ST-575 (Rev. 2/5/26) lists them: (taxes, rate on
# top of the state's 6%, rate on unprepared food). CP capital projects, ECI education
# capital improvement, LO local option, SD school district, TT transportation. Every city
# charges its county's rates, except those in CITY_TAXES.
COUNTY_TAXES = {
    "Abbeville": ("LO", "0.01", "0.01"),
    "Aiken": ("CP, ECI", "0.02", "0"),
    "Allendale": ("CP, LO", "0.02", "0.01"),
    "Anderson": ("ECI", "0.01", "0"),
    "Bamberg": ("CP, LO", "0.02", "0.01"),
    "Barnwell": ("CP, LO", "0.02", "0.01"),
    "Beaufort": ("", "0", "0"),
    "Berkeley": ("ECI, TT, LO", "0.03", "0.02"),
    "Calhoun": ("CP, LO", "0.02", "0.01"),
    "Charleston": ("ECI, TT, LO", "0.03", "0.02"),
    "Cherokee": ("ECI, LO", "0.02", "0.01"),
    "Chester": ("CP, LO", "0.02", "0.01"),
    "Chesterfield": ("ECI, LO", "0.02", "0.01"),
    "Clarendon": ("LO", "0.01", "0.01"),
    "Colleton": ("CP, LO", "0.02", "0.01"),
    "Darlington": ("ECI, LO", "0.02", "0.01"),
    "Dillon": ("SD, LO", "0.02", "0.01"),
    "Dorchester": ("TT", "0.01", "0.01"),
    "Edgefield": ("CP, LO", "0.02", "0.01"),
    "Fairfield": ("LO", "0.01", "0.01"),
    "Florence": ("CP, LO", "0.02", "0.01"),
    "Georgetown": ("CP", "0.01", "0"),
    "Greenville": ("", "0", "0"),
    "Greenwood": ("CP", "0.01", "0"),
    "Hampton": ("LO", "0.01", "0.01"),
    "Horry": ("ECI, TT", "0.02", "0"),
    "Jasper": ("ECI, TT, LO", "0.03", "0.01"),
    "Kershaw": ("ECI, LO", "0.02", "0.01"),
    "Lancaster": ("CP, LO", "0.02", "0.01"),
    "Laurens": ("CP, LO", "0.02", "0.01"),
    "Lee": ("CP, LO", "0.02", "0.01"),
    "Lexington": ("SD", "0.01", "0"),
    "McCormick": ("CP, LO", "0.02", "0.01"),
    "Marion": ("CP, LO", "0.02", "0.01"),
    "Marlboro": ("SD, LO", "0.02", "0.01"),
    "Newberry": ("CP", "0.01", "0"),
    "Oconee": ("", "0", "0"),
    "Orangeburg": ("CP", "0.01", "0"),
    "Pickens": ("LO", "0.01", "0.01"),
    "Richland": ("TT, LO", "0.02", "0.02"),
    "Saluda": ("CP, LO", "0.02", "0.01"),
    "Spartanburg": ("CP", "0.01", "0"),
    "Sumter": ("CP, LO", "0.02", "0.01"),
    "Union": ("LO", "0.01", "0.01"),
    "Williamsburg": ("CP, LO", "0.02", "0.01"),
    "York": ("CP", "0.01", "0"),
}

# Cities with a tax of their own on top of their county's: Census place GEOID ->
# (Census name, county, tax, rate, rate on unprepared food). TD tourism development.
CITY_TAXES = {
    "4549075": ("Myrtle Beach city", "Horry", "TD", "0.01", "0"),
}

SETUP = FlatState("SC", "South Carolina", "0.06", HERE, zip_prefixes=("29",), source="S.C. Code 12-36-910",
                  local_tax=LocalTax(HERE, RATES_SOURCE, rates="local_tax.csv", level="county",
                                     label="local sales tax"),
                  reduced_rate="0")     # unprepared food: no state tax (12-36-2120(75)), the county's food rate
