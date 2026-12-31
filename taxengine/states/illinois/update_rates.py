"""Download Illinois's address rate file and make the small files the engine reads.

    python -m taxengine.states.illinois.update_rates

Since January 1, 2025 a seller outside Illinois collects the tax of the place it ships to
(the Leveling the Playing Field Act), and the Illinois Department of Revenue posts every
mailing address in the state with its rates twice a year, for January 1 and July 1
(https://tax.illinois.gov/research/taxrates/machine-readable-file-address-specific.html):

    AllAddressRatesJan2027.zip       94 million addresses (1 GB): address, city, ZIP,
                                     location, business district, and three total rates
                                     (general, qualifying drugs, groceries)
    AllCountyCityDist2027a.xlsx      the name and county of each location and district

The engine can't carry 94 million addresses, so this script keeps what it needs to give
each one its rate (files in this folder):

    locations.csv     location,name,county,rate,drugs,groceries,effective
                      each location and business district ("01600011R00": Chicago (Cook))
    zip_cities.csv    zip,city,location,addresses
                      the rates most of each ZIP and city's addresses have, and how many
                      addresses that ZIP and city has
    streets.csv.gz    zip,street,low,high,parity,city,location
                      each street, or run of house numbers on one side of it, whose rates
                      are not those (low and high are empty for a whole street)

It does nothing when the newest posted file is already here, and otherwise prints the
locations whose rates changed. It reads the file twice, streaming it through unzip (the archive uses Deflate64, which
Python's zipfile can't read): once to find each street's rates, once for the house
numbers on the streets that have more than one.
"""

import csv
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from ...shared.rate_files import USER_AGENT, write_csv, xlsx_rows

HERE = Path(__file__).resolve().parent
FILES = "https://www.revenue.state.il.us/taxrates"
LOCATION_COLUMNS = ["location", "name", "county", "rate", "drugs", "groceries", "effective"]


def half_years(today):
    """The periods posted around today, newest first: ("Jan2027", "2027a", "2027-01-01"), ..."""
    year = today.year
    periods = [(f"Jul{year}", f"{year}b", f"{year}-07-01"), (f"Jan{year}", f"{year}a", f"{year}-01-01")]
    if today.month >= 7:
        periods.insert(0, (f"Jan{year + 1}", f"{year + 1}a", f"{year + 1}-01-01"))
    return periods


def download(url, path):
    """Save url to path; False when it isn't posted (yet)."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=600) as resp, open(path, "wb") as f:
            if resp.geturl().rstrip("/") != url:      # a missing file redirects to an error page
                return False
            shutil.copyfileobj(resp, f)
    except urllib.error.HTTPError:
        return False
    return True


def address_rows(zip_path):
    """(number, street, city, zip, location, (rate, drugs, groceries)) for each address."""
    seen = {}       # one copy of each location's values, so millions of rows share them
    with subprocess.Popen(["unzip", "-p", str(zip_path)], stdout=subprocess.PIPE, text=True) as unzip:
        next(unzip.stdout)        # the header
        for line in unzip.stdout:
            address, city, _state, zip_code, _plus4, location, district, rate, drugs, groceries = \
                line.rstrip("\r\n").split(",")[:10]
            number, _, street = address.strip().partition(" ")
            key = (location + district, rate, drugs, groceries)
            if key not in seen:
                seen[key] = (key[0], (_percent(rate), _percent(drugs), _percent(groceries)))
            yield (number, street.upper(), city.upper(), zip_code[:5]) + seen[key]


def _percent(text):
    """'10.25' -> '0.1025'."""
    return f"{(Decimal(text or '0') / 100).normalize():f}"


def summarize(rows):
    """{(zip, city, street): Counter({(location, rates): addresses})}."""
    streets = defaultdict(Counter)
    for _number, street, city, zip_code, location, rates in rows:
        streets[(zip_code, city, street)][(location, rates)] += 1
    return streets


def _main(counts):
    """The (location, rates) of most addresses among {(location, rates): count}: by rates
    first, so a ZIP split between a town and its business district goes to the one with
    more addresses; ties go to the lower rates."""
    by_rates = Counter()
    for (_location, rates), n in counts.items():
        by_rates[rates] += n
    rates = min(by_rates, key=lambda r: (-by_rates[r], tuple(Decimal(x) for x in r)))
    return max((k for k in counts if k[1] == rates), key=lambda k: (counts[k], k[0]))


def _rates(counts):
    return {rates for _location, rates in counts}


def build(streets, numbers):
    """(zip_cities rows, streets rows, {location: rates}) from summarize() and, for the
    streets with more than one rate, numbers = {(zip, city, street): [(number, location, rates), ...]}."""
    places = defaultdict(Counter)
    for (zip_code, city, _street), counts in streets.items():
        places[(zip_code, city)].update(counts)
    fallback = {place: _main(counts) for place, counts in places.items()}
    zip_cities = [(z, city, fallback[(z, city)][0], sum(places[(z, city)].values())) for z, city in sorted(fallback)]
    rows = []
    for (zip_code, city, street), counts in sorted(streets.items()):
        usual = fallback[(zip_code, city)][1]
        if len(_rates(counts)) == 1:
            location, rates = counts.most_common(1)[0][0]
            if rates != usual:
                rows.append((zip_code, street, "", "", "", city, location))
            continue
        for parity in ("O", "E"):
            side = sorted((int(n), loc, rates) for n, loc, rates in numbers[(zip_code, city, street)]
                          if n.isdigit() and int(n) % 2 == (parity == "O"))
            run = []
            for entry in side + [None]:
                if run and (entry is None or entry[2] != run[0][2]):
                    if run[0][2] != usual:
                        location = Counter(loc for _n, loc, _r in run).most_common(1)[0][0]
                        rows.append((zip_code, street, run[0][0], run[-1][0], parity, city, location))
                    run = []
                if entry is not None:
                    run.append(entry)
    rates = {}
    for counts in streets.values():
        for location, location_rates in counts:
            rates[location] = location_rates
    return zip_cities, rows, rates


def location_names(xlsx_path):
    """{location: (name, county)} from the Department's county, city and district list."""
    names = {}
    for row in xlsx_rows(xlsx_path):
        if len(row) > 4 and len(row[0]) == 11 and row[0][:8].isdigit():
            district = row[4].strip()
            names[row[0]] = (f"{row[1].strip()}: {district.title()}" if district else row[1].strip(), row[2].strip())
    return names


def write(folder, effective, zip_cities, rows, rates, names):
    folder = Path(folder)
    write_csv(folder / "locations.csv", LOCATION_COLUMNS,
              [(loc, *names.get(loc, (f"Location {loc}", "")), *rates[loc], effective) for loc in sorted(rates)])
    write_csv(folder / "zip_cities.csv", ["zip", "city", "location", "addresses"], zip_cities)
    write_csv(folder / "streets.csv.gz", ["zip", "street", "low", "high", "parity", "city", "location"], rows)


def current_locations(folder=HERE):
    """{location: row} of the files in the folder now ({} before the first build)."""
    path = Path(folder) / "locations.csv"
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {r["location"]: r for r in csv.DictReader(f)}


def changes(old, new):
    """Lines listing the locations whose rates changed, for the pull request."""
    out = []
    for loc in sorted(set(old) | set(new)):
        before = tuple(old[loc][k] for k in ("rate", "drugs", "groceries")) if loc in old else None
        after = tuple(new[loc][k] for k in ("rate", "drugs", "groceries")) if loc in new else None
        if before != after:
            name = (new.get(loc) or old[loc])["name"]
            out.append(f"{name} ({loc}): {'/'.join(before) if before else 'new'} -> {'/'.join(after) if after else 'gone'}")
    return out


def main(today=None):
    old = current_locations()
    posted = next(iter(old.values()), {}).get("effective")
    with tempfile.TemporaryDirectory() as tmp:
        for month, half, effective in half_years(today or date.today()):
            if effective == posted:
                print(f"Illinois: the files from {effective} are already here")
                return
            zip_path, xlsx_path = Path(tmp) / "addresses.zip", Path(tmp) / "names.xlsx"
            if download(f"{FILES}/AllAddressRates{month}.zip", zip_path) and \
                    download(f"{FILES}/AllCountyCityDist{half}.xlsx", xlsx_path):
                break
        else:
            sys.exit("No Illinois address rate file is posted")
        print(f"Illinois rates from {effective}: reading the address file", file=sys.stderr)
        streets = summarize(address_rows(zip_path))
        mixed = {key for key, counts in streets.items() if len(_rates(counts)) > 1}
        numbers = defaultdict(list)
        for number, street, city, zip_code, location, rates in address_rows(zip_path):
            if (zip_code, city, street) in mixed:
                numbers[(zip_code, city, street)].append((number, location, rates))
        write(HERE, effective, *build(streets, numbers), location_names(xlsx_path))
    print(f"Illinois rates from {effective} (general/drugs/groceries):")
    print("\n".join(changes(old, current_locations())) or "no rate changes")


if __name__ == "__main__":
    main()
