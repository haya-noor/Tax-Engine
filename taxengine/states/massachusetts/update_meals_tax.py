"""Rebuild meals_tax.csv and zip_towns.csv (see taxengine/shared/local_meals_tax.py).

    python -m taxengine.states.massachusetts.update_meals_tax

meals_tax.csv: the cities and towns with a local meals excise, from the Department of
Revenue's "Local Adoption of Meals Excise" report (all its pages). zip_towns.csv: the
towns each ZIP code reaches into, largest land area first, from the Census Bureau's
2020 ZCTA to county subdivision file.
"""

import csv
import html
import http.cookiejar
import io
import re
import urllib.request
from collections import defaultdict
from pathlib import Path

from . import MEALS_TAX_SOURCE

HERE = Path(__file__).resolve().parent
CENSUS = "https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_cousub20_natl.txt"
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


def zip_towns():
    """{ZIP: [town, ...]}, largest land area first; a town that only shares water with the
    ZIP is left out, unless the ZIP is all water."""
    text = urllib.request.urlopen(CENSUS).read().decode("utf-8-sig")
    towns = defaultdict(list)
    for r in csv.DictReader(io.StringIO(text), delimiter="|"):
        if r["GEOID_COUSUB_20"].startswith("25") and r["GEOID_ZCTA5_20"]:     # 25: Massachusetts
            name = re.sub(r" (town|city|Town city)$", "", r["NAMELSAD_COUSUB_20"])
            if name != "County subdivisions not defined":
                towns[r["GEOID_ZCTA5_20"]].append((int(r["AREALAND_PART"]), name))
    return {z: [n for land, n in sorted(parts, reverse=True) if land or not any(l for l, _ in parts)]
            for z, parts in sorted(towns.items())}


def write(name, header, rows):
    with open(HERE / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main():
    meals = sorted(meals_rows())
    write("meals_tax.csv", ["town", "rate", "effective"], meals)
    towns = zip_towns()
    write("zip_towns.csv", ["zip", "towns"], ((z, ";".join(t)) for z, t in towns.items()))
    print(f"{len(meals)} towns with a meals excise; {len(towns)} ZIP codes")


if __name__ == "__main__":
    main()
