"""Rebuild Alaska's rate files from the Alaska Remote Seller Sales Tax Commission.

    python -m taxengine.states.alaska.update_rates

From the commission's monthly rate sheets (https://arsstc.org/business-sellers/tax-rates/):
    places.csv      place,level,rate,effective,months,code,sheet   each member city and
                    borough (level "county" for a borough), its rate (a seasonal rate has the
                    months it applies, "4-9"), the day remote sellers start collecting it, its
                    tax filing code, and the day of the rate sheet
    caps.csv        place,item,service,transaction,source    the part of a sale each member taxes
                    (Tax Caps tab; blank: no cap of that kind)
    zip_places.csv  zip,city,places                          for each ZIP code and the city its
                    addresses give, the members that tax there ("99603,HOMER,Kenai Peninsula
                    Borough;Homer"); one row per part of the ZIP inside and outside city limits
From the commission's tax lookup (https://alaska.ttr.services/), for each member in place_ids.csv:
    exemptions.csv  place,category,effective,source          the product categories a member
                    exempts, with its code section

place_ids.csv (id,place) names the commission lookup's id for each member; a new member
needs a row (the update stops and says which).
"""

import csv
import json
import re
import time
import urllib.request
from collections import defaultdict
from datetime import date
from decimal import Decimal

from ...shared.rate_files import USER_AGENT, fetch, write_csv, xlsx_date, xlsx_rows
from . import CATEGORY_ITEMS, DIGITAL, HERE, LOOKUP_API

RATE_SHEETS = "https://arsstc.org/business-sellers/tax-rates/"
SHEET = re.compile(r'https://arsstc\.org/wp-content/uploads/\d{4}/\d{2}/AR[RS]STC-Sales-Tax-Rate-Sheet-'
                   r'(with-Zip-Codes-)?(\d{1,2})-(\d{1,2})-(\d{2,4})(_updated)?\.xlsx')
GENERAL = "General Remote Sales Tax"
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                       "nov", "dec"), 1)}
# A limited exemption that depends only on the product, not on who sells or buys it; the
# update taxes every other limited or seasonal exemption (most are for certain sellers, such
# as stores in the food stamp program), so tax is never under-collected.
PRODUCT_EXEMPTIONS = {
    # "Essential food" as the Food and Nutrition Act defines food (7 USC 2012(k)): food for
    # home use, which takes in candy, soft drinks and water but not hot food or supplements
    ("Juneau, City and Borough", "Grocery Food"),
}


def key(name):
    """How the commission's files name a member, reduced so they match: "Adak, City of",
    "Adak City" and "Adak" -> "adak"; "Saint Paul City" -> "st. paul"."""
    name = name.lower().replace("saint ", "st. ")
    name = re.sub(r"\b(city and borough|municipality|borough|city|county|district|of)\b", "", name)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z. -]", "", name)).strip(" ,.")


def place_name(name):
    """The sheet's name, as addresses and invoices show it: "Homer City" -> "Homer"."""
    return re.sub(r"\s+City$", "", name.strip())


def latest_sheets(page):
    """(general sheet URL, ZIP sheet URL, day) of the newest rate sheets the page links to."""
    found = {}
    for m in SHEET.finditer(page):
        year = int(m.group(4)) % 100 + 2000
        day = date(year, int(m.group(2)), int(m.group(3)))
        found.setdefault(day, {})["zip" if m.group(1) else "general"] = m.group(0)
    days = [d for d, urls in found.items() if len(urls) == 2]
    if not days:
        raise SystemExit(f"{RATE_SHEETS} links no rate sheets; try again later")
    day = max(days)
    return found[day]["general"], found[day]["zip"], day


def fetch_sheet(url, tries=3):
    """A rate sheet's bytes. The site now and then answers with a web page instead; ask again."""
    for attempt in range(tries):
        data = fetch(url)
        if data.startswith(b"PK"):
            return data
        time.sleep(5 * (attempt + 1))
    raise SystemExit(f"{url} is not a spreadsheet; try again later")


def rate(text):
    """A rate cell ("3.5000000000000003E-2") as a Decimal (0.035); None for an empty or text cell."""
    try:
        return Decimal(text.strip()).quantize(Decimal("0.00001")).normalize()
    except ArithmeticError:
        return None


def months(text):
    """"April - Sept" -> "4-9"."""
    first, last = (MONTHS[part.strip().lower()[:3]] for part in text.split("-"))
    return f"{first}-{last}"


def general_places(rows):
    """[place, level, rate, effective, months, code] for each member on the General tab, with
    each seasonal rate (listed under the members) as a row of its own."""
    places, seasonal, section = {}, {}, "rates"
    for row in rows:
        row += [""] * (13 - len(row))
        first = row[0].strip()
        if first.startswith("Member cities with seasonal rates"):
            section = "seasonal"
        elif first.startswith("Member cities with seasonal grocery"):
            section = "done"        # for stores in the food stamp program only: not remote sellers
        elif section == "seasonal" and first:
            high, high_months, low, low_months = [c for c in row[1:] if c.strip()][:4]
            seasonal[key(first)] = [(rate(high), months(high_months)), (rate(low), months(low_months))]
        elif section == "rates" and rate(row[12]) is not None:
            if rate(row[1]) is not None:
                places[key(first)] = [place_name(first), "county", rate(row[1]), xlsx_date(row[4]), "", row[2]]
            if row[6].strip():
                places[key(row[6])] = [place_name(row[6]), "city", rate(row[7]), xlsx_date(row[10]), "", row[8]]
    out = []
    for k, (name, level, r, start, _, code) in places.items():
        for season_rate, season in seasonal.get(k, [(r, "")]):
            out.append([name, level, season_rate, start, season, code])
    return out


def caps(rows, names):
    """[place, item, service, transaction, source] for each member with a cap."""
    found = defaultdict(dict)
    kinds = {"single item": "item", "single service": "service", "transaction": "transaction"}
    for row in rows[1:]:
        row += [""] * (6 - len(row))
        kind = next((k for text, k in kinds.items() if text in row[2].lower()), None)
        if kind and row[1].strip() == "Y" and rate(row[3]) is not None:
            place = names.get(key(row[0]))
            if place is None:
                raise ValueError(f"the Tax Caps tab's {row[0]!r} is not a member on the General tab")
            found[place][kind] = f"{Decimal(row[3]):f}"
            found[place]["source"] = row[5].strip()
    return [[p, c.get("item", ""), c.get("service", ""), c.get("transaction", ""), c["source"]]
            for p, c in sorted(found.items())]


def zip_places(rows, places):
    """[zip, city, members] for each row of the ZIP sheet, matched to members by tax filing code."""
    by_code = {str(p[5]).strip(): p[0] for p in places}
    by_key = {key(p[0]): p[0] for p in places}
    out = set()
    for row in rows[1:]:
        row += [""] * (13 - len(row))
        zip5, city = row[0].strip().zfill(5), re.sub(r"\s+", " ", row[4].strip().upper())
        members = []
        inside = row[6].strip() == "I"
        for code, name, share, named in ((row[3], row[2], row[8], False), (row[5], row[4], row[9], inside)):
            # a member is named by its filing code, or by name inside city limits, even at 0%
            # (Chignik, whose code the sheet misprints, taxes only in summer)
            member = by_code.get(code.strip()) or (by_key.get(key(name)) if named else None)
            if member is None and share.strip() and Decimal(share):
                member = by_key.get(key(name))
                if member is None:
                    raise ValueError(f"ZIP {zip5}: {name} ({code}) taxes {share}% but is not a member on the "
                                     f"General tab")
            if member:
                members.append(member)
        out.add((zip5, city, ";".join(members)))
    return sorted(out)


def lookup(method, data):
    """The commission tax lookup's answer to one request (see LOOKUP_API)."""
    req = urllib.request.Request(f"{LOOKUP_API}/{method}", data=json.dumps(data).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.load(resp)


def exemptions(ids, starts, today):
    """[place, category, effective, source] for each category a member exempts, from the
    commission's answers (the latest answer per item that has started). starts: {place: the
    day it started collecting}; an exemption of remote sales from before then gave way when the
    member adopted the Remote Seller Sales Tax Code (Elim's 2014 answer)."""
    items = defaultdict(list)
    for category, item in CATEGORY_ITEMS.items():
        items[item].append(category)
    answers = lookup("answers.taxabilities.list", {"placeIds": sorted(int(i) for i in ids), "libraryIds": [1]})
    latest = {}
    for a in answers["answers"]:
        place, item = ids[str(a["placeId"])], a["item"]["name"].strip()
        if item in items and a["effectiveAt"] <= today.isoformat():
            if (place, item) not in latest or latest[(place, item)]["effectiveAt"] < a["effectiveAt"]:
                latest[(place, item)] = a
    out, review = [], []
    for (place, item), a in sorted(latest.items()):
        decision = a["decision"]["name"]
        if item == DIGITAL and starts.get(place) and a["effectiveAt"] < starts[place].isoformat():
            decision = "Superseded by the Remote Seller Sales Tax Code"
        if decision == "Exempt" or (place, item) in PRODUCT_EXEMPTIONS:
            cites = a.get("citations") or []
            cites = [cites] if isinstance(cites, dict) else cites
            source = "; ".join(c["text"].strip() for c in cites if c.get("text")) or a["explanation"].strip()
            out += [[place, c, a["effectiveAt"], source] for c in items[item]]
        elif decision != "Taxable":
            review.append(f"{place}: {item}: {decision}, taxed: {a['explanation'].strip()[:200]}")
    for line in review:
        print("  review", line)
    return sorted(out)


def main():
    general_url, zip_url, day = latest_sheets(fetch(RATE_SHEETS).decode("utf-8", "replace"))
    print(f"Alaska rate sheets of {day}: {general_url}")
    sheet = HERE / "rate-sheet.xlsx"
    zip_sheet = HERE / "zip-sheet.xlsx"
    try:
        sheet.write_bytes(fetch_sheet(general_url))
        zip_sheet.write_bytes(fetch_sheet(zip_url))
        places = general_places(list(xlsx_rows(sheet, GENERAL)))
        names = {key(p[0]): p[0] for p in places}
        cap_rows = caps(list(xlsx_rows(sheet, "Tax Caps")), names)
        zips = zip_places(list(xlsx_rows(zip_sheet)), places)
    finally:
        sheet.unlink(missing_ok=True)
        zip_sheet.unlink(missing_ok=True)
    with open(HERE / "place_ids.csv", newline="", encoding="utf-8") as f:
        ids = {r["id"]: r["place"] for r in csv.DictReader(f)}
    missing = sorted(set(names.values()) - set(ids.values()))
    if missing:
        raise SystemExit(f"Add the commission lookup's id for {', '.join(missing)} to place_ids.csv")
    write_csv(HERE / "places.csv", ["place", "level", "rate", "effective", "months", "code", "sheet"],
              [[p[0], p[1], p[2], p[3].isoformat() if p[3] else "", p[4], p[5], day.isoformat()] for p in places])
    write_csv(HERE / "caps.csv", ["place", "item", "service", "transaction", "source"], cap_rows)
    write_csv(HERE / "zip_places.csv", ["zip", "city", "places"], zips)
    starts = {p[0]: p[3] for p in places}
    write_csv(HERE / "exemptions.csv", ["place", "category", "effective", "source"],
              exemptions(ids, starts, date.today()))
    print(f"{len(places)} rates, {len(cap_rows)} caps, {len(zips)} ZIP rows")


if __name__ == "__main__":
    main()
