"""Rebuild meals_tax.csv and zip_towns.csv (see taxengine/shared/local_tax.py).

    python -m taxengine.states.massachusetts.update_meals_tax

meals_tax.csv: the cities and towns with a local meals excise, from the Department of
Revenue's "Local Adoption of Meals Excise" report (all its pages). zip_towns.csv: the
towns each ZIP code reaches into, largest land area first, from the Census Bureau's
2020 ZCTA to county subdivision file.
"""

import html
import http.cookiejar
import re
import urllib.request

from ...shared.local_tax import census_zip_towns
from ...shared.rate_files import write_csv
from . import HERE, MEALS_TAX_SOURCE

DOR_NAMES = {"Manchester By The Sea": "Manchester-by-the-Sea"}     # the Census spelling


def dor_pages():
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    first = opener.open(MEALS_TAX_SOURCE).read().decode("utf-8", "replace")
    yield first
    pages = int(re.search(r'id="tblLocalOptionsTax-PageOfPages"[^>]*>(\d+)<', first).group(1))
    cache = re.search(r"rdDataCache=(\d+)", first).group(1)
    for n in range(2, pages + 1):
        url = f"{MEALS_TAX_SOURCE}&tblLocalOptionsTax-PageNr={n}&rdDataCache={cache}&rdNewPageNr=True1"
        yield opener.open(url).read().decode("utf-8", "replace")


def meals_rows():
    """(town, rate, ISO effective date) for every town with a meals excise."""
    for page in dor_pages():
        table = page[page.find('id="tblLocalOptionsTax" cellspacing'):]
        table = table[:table.find("</TABLE>")]
        for tr in re.findall(r"<TR[^>]*>(.*?)</TR>", table, re.S | re.I):
            cells = [html.unescape(re.sub(r"<[^>]+>", "", td)).strip()
                     for td in re.findall(r"<TD[^>]*>(.*?)</TD>", tr, re.S | re.I)]
            if len(cells) >= 4 and cells[2]:
                month, day, year = cells[3].split("/")
                rate = str(float(cells[2].rstrip("%")) / 100)
                yield DOR_NAMES.get(cells[1], cells[1]), rate, f"{year}-{int(month):02d}-{int(day):02d}"


def main():
    meals = sorted(meals_rows())
    write_csv(HERE / "meals_tax.csv", ["town", "rate", "effective"], meals)
    # 25: Massachusetts. "Easthampton Town city" -> "Easthampton".
    towns = census_zip_towns("25", lambda name, county: re.sub(r" (town|city|Town city)$", "", name))
    write_csv(HERE / "zip_towns.csv", ["zip", "towns"], ((z, ";".join(t)) for z, t in towns.items()))
    print(f"{len(meals)} towns with a meals excise; {len(towns)} ZIP codes")


if __name__ == "__main__":
    main()
