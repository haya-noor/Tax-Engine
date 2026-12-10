"""Download an SST state's rate and boundary files and make the small files the engine reads.

    python -m taxengine.shared.sst_update OH                 # download from streamlinedsalestax.org
    python -m taxengine.shared.sst_update OH --rates OHR2026Q4SEP17.csv --boundary OHB2026Q4SEP17.zip

The Streamlined Sales Tax Governing Board posts every member state's files on
https://www.streamlinedsalestax.org/for-states/rate-and-boundary-files, named like
OHR2026Q4SEP17.csv (Ohio, Rates, 2026 Q4, posted September 17) and
OHB2026Q4SEP17.zip (Boundary). A state can post a corrected file in the same
quarter; the latest one wins.

For each quarter this writes, in the state's folder (see sst_files.py):

    Rates_<YYYY>Q<n>.csv   the rate file as published
    Zip5_<YYYY>Q<n>.csv    each ZIP's main tax area and the share of the ZIP it covers
    Zip4_<YYYY>Q<n>.csv    ZIP+4 ranges, for ZIPs that cross a tax boundary only
    Addr_<YYYY>Q<n>.csv    street ranges, for ZIPs that cross a tax boundary only
    Source_<YYYY>Q<n>.txt  which published files they were made from

and removes quarters that have ended. It prints a summary of what changed.
"""

import argparse
import csv
import re
import shutil
import sys
import tempfile
import urllib.request
from collections import defaultdict
from datetime import date
from pathlib import Path

from .sst_files import (ADDR_COLUMNS, OPEN_END, QUARTER_FILE, ZIP4_COLUMNS, ZIP5_COLUMNS, COUNTY_TYPE,
                        STATE_TYPE, load_sst_rates, quarter_start, read_boundary, read_text_rows)

SITE = "https://www.streamlinedsalestax.org"
LISTINGS = {
    "R": f"{SITE}/ratesandboundry/Rates/",          # where the site's rate files page leads
    "B": f"{SITE}/ratesandboundry/Boundary/",
}
MONTHS = {m: i for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
USER_AGENT = "tax-engine-rate-update/1.0"


def _get(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=timeout)


def published_files(state, kind, html):
    """{'2026Q4': url} of the latest posted file per quarter, from a listing page.

    kind: 'R' (rates) or 'B' (boundary). Names look like OHR2026Q4SEP17.csv.
    """
    pattern = re.compile(rf"""["']([^"']*/({state}{kind}(\d{{4}})Q([1-4])([A-Z]{{3}})(\d{{1,2}})\.(?:csv|zip)))["']""",
                         re.IGNORECASE)
    found = {}
    for url, name, year, q, month, day in pattern.findall(html):
        quarter = f"{year}Q{q}"
        # posted date, to pick the latest: a December post for a Q1 file is the year before
        posted = (int(year) - (1 if MONTHS.get(month.upper(), 0) > int(q) * 3 else 0),
                  MONTHS.get(month.upper(), 0), int(day))
        url = url if url.startswith("http") else SITE + "/" + url.lstrip("/")
        if quarter not in found or posted > found[quarter][0]:
            found[quarter] = (posted, url, name)
    return {q: (url, name) for q, (_, url, name) in found.items()}


def _write(path, columns, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(columns)
        w.writerows(rows)


def _zips(low, high):
    """The 5-digit ZIPs from low to high."""
    lo, hi = int(low), int(high or low)
    if hi < lo or hi - lo > 1000:
        hi = lo
    return [f"{z:05d}" for z in range(lo, hi + 1)]


def _plus4_count(low, high):
    try:
        return max(int(high) - int(low) + 1, 1)
    except ValueError:
        return 1


def build_quarter(rates_file, boundary_file, state_fips, out_dir, quarter, sources=()):
    """Write the derived files for one quarter. Returns counts of what was written."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    day = quarter_start(quarter[:4], quarter[-1])

    rows = [r for r in read_text_rows(rates_file)]
    _write(out_dir / f"Rates_{quarter}.csv", rows[0], rows[1:]) if rows else None
    rates = load_sst_rates(rates_file)

    def current(rec):
        return rec.begin <= day <= rec.end or rec.begin > day      # in effect now, or later this quarter

    def area(rec):
        return rec.juris.taxing(rates).key()

    # Pass 1: the state's ZIP-level record for each ZIP, and how much of each ZIP each
    # tax area covers (ZIP+4 values and street ranges), to find ZIPs that cross a line.
    cover = defaultdict(lambda: defaultdict(int))
    zip_level = defaultdict(set)
    for rec in read_boundary(boundary_file, state_fips):
        if not current(rec):
            continue
        if rec.kind == "4":
            for z in _zips(rec.zip_code, rec.zip_high):
                cover[z][area(rec)] += _plus4_count(rec.plus4_low, rec.plus4_high)
        elif rec.kind == "A":
            cover[rec.zip_code][area(rec)] += 1
        else:
            for z in _zips(rec.zip_code, rec.zip_high):
                zip_level[z].add(area(rec))

    zip5_rows, split = [], set()
    for z in sorted(set(cover) | set(zip_level)):
        areas = cover.get(z) or {k: 1 for k in zip_level[z]}
        total = sum(areas.values())
        if len(zip_level.get(z, ())) == 1:
            key = next(iter(zip_level[z]))          # the state's own ZIP-level assignment
        else:
            key = max(areas.items(), key=lambda kv: (kv[1], kv[0]))[0]
        if len(set(areas) | zip_level.get(z, set())) > 1:
            split.add(z)
        zip5_rows.append([z, key, f"{areas.get(key, 0) / total:.4f}", day, OPEN_END])
    _write(out_dir / f"Zip5_{quarter}.csv", ZIP5_COLUMNS, zip5_rows)

    # Pass 2: ZIP+4 and street ranges, only for ZIPs that cross a tax boundary.
    zip4_rows = set()
    streets = defaultdict(set)      # (zip, pre, street, suffix, post) -> {(low, high, parity, area, begin, end)}
    for rec in read_boundary(boundary_file, state_fips):
        if not current(rec):
            continue
        if rec.kind == "4":
            for z in _zips(rec.zip_code, rec.zip_high):
                if z in split:
                    zip4_rows.add((z, rec.plus4_low.zfill(4), rec.plus4_high.zfill(4), area(rec), rec.begin, rec.end))
        elif rec.kind == "A" and rec.zip_code in split and rec.street:
            streets[(rec.zip_code, rec.pre_dir, rec.street, rec.suffix, rec.post_dir)].add(
                (rec.low, rec.high, rec.odd_even or "B", area(rec), rec.begin, rec.end))
    addr_rows = []
    for (z, pre, street, suffix, post), ranges in streets.items():
        if len({r[3] for r in ranges}) == 1:
            # The whole street is in one tax area within this ZIP: one row covers it.
            begin = min(r[4] for r in ranges)
            end = max(r[5] for r in ranges)
            addr_rows.append([z, "0", "999999", "B", pre, street, suffix, post, "", next(iter(ranges))[3], begin, end])
        else:
            for low, high, parity, key, begin, end in ranges:
                addr_rows.append([z, low, high, parity, pre, street, suffix, post, "", key, begin, end])
    _write(out_dir / f"Zip4_{quarter}.csv", ZIP4_COLUMNS, sorted(zip4_rows))
    _write(out_dir / f"Addr_{quarter}.csv", ADDR_COLUMNS, sorted(addr_rows))
    (out_dir / f"Source_{quarter}.txt").write_text("\n".join(sources) + "\n", encoding="utf-8")
    return {"zips": len(zip5_rows), "split_zips": len(split), "zip4_rows": len(zip4_rows),
            "address_rows": len(addr_rows)}


def remove_ended(out_dir, today=None):
    """Delete the files of quarters that a later, started quarter replaces."""
    today = (today or date.today()).strftime("%Y%m%d")
    out_dir = Path(out_dir)
    quarters = sorted({m.group(2) + "Q" + m.group(3) for p in out_dir.iterdir()
                       for m in [QUARTER_FILE.match(p.name)] if m})
    started = [q for q in quarters if quarter_start(q[:4], q[-1]) <= today]
    removed = []
    for q in started[:-1]:
        for p in out_dir.glob(f"*_{q}.*"):
            p.unlink()
        removed.append(q)
    return removed


def rate_changes(old_file, new_file, state_fips, names=None):
    """Lines describing state and county rate changes between two rate files."""
    old, new = load_sst_rates(old_file), load_sst_rates(new_file)
    names = names or {}
    out = []

    def latest(rates, key):
        rows = rates.get(key)
        return max(rows, key=lambda r: r.begin).general_interstate if rows else None

    for key in sorted(set(old) | set(new)):
        before, after = latest(old, key), latest(new, key)
        if before != after:
            jtype, fips = key
            label = ("State" if jtype == STATE_TYPE else
                     f"{names.get(fips, fips)} County" if jtype == COUNTY_TYPE else f"District {fips} (type {jtype})")
            out.append(f"{label}: {before if before is not None else 'none'} -> {after if after is not None else 'none'}")
    return out


def update(state_package, today=None, fetch=_get):
    """Download and build every published quarter that isn't here yet. Returns summary lines."""
    state = state_package.STATE
    out_dir = Path(state_package.SST_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    listings = {kind: published_files(state, kind, fetch(url).read().decode("utf-8", "replace"))
                for kind, url in LISTINGS.items()}
    summary = []
    for quarter in sorted(set(listings["R"]) & set(listings["B"])):
        if quarter_start(quarter[:4], quarter[-1]) < _current_quarter_start(today):
            continue        # ended
        (rates_url, rates_name), (bound_url, bound_name) = listings["R"][quarter], listings["B"][quarter]
        source = out_dir / f"Source_{quarter}.txt"
        if source.exists() and source.read_text().split() == [rates_name, bound_name]:
            continue        # already built from these files
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for url, name in ((rates_url, rates_name), (bound_url, bound_name)):
                path = Path(tmp) / name
                with fetch(url) as resp, open(path, "wb") as f:
                    shutil.copyfileobj(resp, f)
                paths.append(path)
            previous = sorted(out_dir.glob("Rates_*.csv"))
            stats = build_quarter(paths[0], paths[1], state_package.STATE_FIPS, out_dir, quarter,
                                  (rates_name, bound_name))
        summary.append(f"{state} {quarter}: built from {rates_name} and {bound_name} "
                       f"({stats['zips']} ZIPs, {stats['split_zips']} cross a tax boundary)")
        earlier = [p for p in previous if p.name != f"Rates_{quarter}.csv"]
        if earlier:
            changes = rate_changes(earlier[-1], out_dir / f"Rates_{quarter}.csv", state_package.STATE_FIPS,
                                   getattr(state_package, "COUNTY_NAMES", {}))
            summary += [f"  {c}" for c in changes] or ["  no state or county rate changes"]
    removed = remove_ended(out_dir, today)
    summary += [f"{state} {q}: removed (ended)" for q in removed]
    return summary


def _current_quarter_start(today=None):
    today = today or date.today()
    return quarter_start(today.year, (today.month - 1) // 3 + 1)


def main(argv=None):
    from ..states import STATES
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("state", help="two-letter state code, e.g. OH")
    parser.add_argument("--rates", help="a rate file you downloaded (skips the download)")
    parser.add_argument("--boundary", help="a boundary file you downloaded (.zip or .csv)")
    parser.add_argument("--quarter", help="the quarter of --rates/--boundary, e.g. 2026Q4 (default: from the names)")
    args = parser.parse_args(argv)
    package = STATES.get(args.state.upper())
    if package is None or not hasattr(package, "SST_DIR"):
        parser.error(f"{args.state} is not set up as an SST state in taxengine/states/")
    if args.rates or args.boundary:
        if not (args.rates and args.boundary):
            parser.error("give both --rates and --boundary")
        found = re.search(r"(\d{4})Q([1-4])", Path(args.rates).name)
        quarter = args.quarter or (found and f"{found.group(1)}Q{found.group(2)}")
        if not quarter:
            parser.error("say which quarter with --quarter, e.g. 2026Q4")
        stats = build_quarter(args.rates, args.boundary, package.STATE_FIPS, package.SST_DIR, quarter,
                              (Path(args.rates).name, Path(args.boundary).name))
        print(f"{package.STATE} {quarter}: {stats}")
        return 0
    for line in update(package) or ["no new files"]:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
