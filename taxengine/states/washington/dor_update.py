"""Download Washington's quarterly rate files from the Department of Revenue (DOR).

    python -m taxengine.states.washington.dor_update            # into dor-files/
    python -m taxengine.states.washington.dor_update --dry-run  # only say what it would do

DOR posts each quarter's files about 30 days before the quarter starts, on
https://dor.wa.gov/taxes-rates/sales-use-tax-rates/downloadable-database
(rates change on January 1, April 1, July 1 and October 1).

For the current quarter and the next one (when it is posted) this writes:

- Rates_YYQn.csv: DOR's location codes, names and rates, as DOR publishes them.
- Zip5_YYQn.csv: one row per 5-digit ZIP, made from DOR's ZIP+4 file. When a
  ZIP covers more than one location, the row is the location that covers most
  of its ZIP+4 codes; SHARE says how much (1 means the whole ZIP). This is the
  backup for an invoice whose street address DOR's lookup can't place.

Files for quarters that have ended are removed. The engine picks the files in
effect on the day it calculates (see address_rates.py), so next quarter's files
can be added early. A GitHub Action runs this every month and opens a pull
request when anything changed (.github/workflows/update-wa-rates.yml).
"""

import argparse
import csv
import io
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from .address_rates import DEFAULT_DOR_DIR, RATES_COLUMNS, ZIP4_COLUMNS, _rows

PAGE = "https://dor.wa.gov/taxes-rates/sales-use-tax-rates/downloadable-database"
ZIP5_COLUMNS = ["ZIP", "CODE", "STATE", "LOCAL", "RATE", "SHARE", "EFF_START", "EFF_END"]
USER_AGENT = "taxengine-rate-update/1.0"


def quarter_of(day):
    """date(2026, 12, 1) -> (26, 4)."""
    return day.year % 100, (day.month - 1) // 3 + 1


def next_quarter(q):
    yy, n = q
    return (yy + 1, 1) if n == 4 else (yy, n + 1)


def quarter_name(q):
    return f"{q[0]:02d}Q{q[1]}"


def find_links(html, base=PAGE):
    """{(yy, n): {"rates": url, "zip4": url}} from the download page.

    Rates_26Q4.zip is the rates file; Zip4Q426C.zip the short ZIP+4 file
    (5-digit ZIPs with ZIP+4 ranges). The folder in the URL is the upload
    month, so the links are read from the page instead of being guessed.
    """
    found = defaultdict(dict)
    for href in re.findall(r'href="([^"]+\.zip)"', html, flags=re.IGNORECASE):
        name = href.rsplit("/", 1)[-1]
        url = urllib.parse.urljoin(base, href)
        m = re.fullmatch(r"Rates_(\d\d)Q([1-4])\.zip", name, flags=re.IGNORECASE)
        if m:
            found[(int(m.group(1)), int(m.group(2)))]["rates"] = url
        m = re.fullmatch(r"Zip4Q([1-4])(\d\d)C\.zip", name, flags=re.IGNORECASE)
        if m:
            found[(int(m.group(2)), int(m.group(1)))]["zip4"] = url
    return dict(found)


def fetch(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def unzip_csv(data):
    """The one CSV/TXT file inside a DOR zip, as text."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = [n for n in z.namelist() if n.lower().endswith((".csv", ".txt"))]
        if len(names) != 1:
            raise ValueError(f"expected one CSV in the zip, found {names}")
        return z.read(names[0]).decode("utf-8-sig")


def zip5_rows(zip4_text):
    """Rows for Zip5_YYQn.csv from the text of DOR's short ZIP+4 file."""
    tmp = io.StringIO(zip4_text)
    covered = defaultdict(lambda: defaultdict(int))     # zip5 -> code -> number of ZIP+4 codes
    info = {}                                           # (zip5, code) -> the row's rates and dates
    for rec in _rows_from(tmp, ZIP4_COLUMNS):
        zip5, code = rec["ZIP"].zfill(5), rec["CODE"].zfill(4)
        low, high = int(rec["PLUS4_LOW"] or 0), int(rec["PLUS4_HIGH"] or 0)
        covered[zip5][code] += max(high - low + 1, 1)
        info[(zip5, code)] = rec
    out = []
    for zip5 in sorted(covered):
        codes = covered[zip5]
        total = sum(codes.values())
        code = max(sorted(codes), key=lambda c: codes[c])     # most ZIP+4 codes; ties: lowest code
        rec = info[(zip5, code)]
        share = (Decimal(codes[code]) / total).quantize(Decimal("0.0001"))
        out.append([zip5, code, rec["STATE"], rec["LOCAL"], rec["TOT_RATE"], str(share),
                    rec["EFF_START"], rec["EFF_END"]])
    return out


def _rows_from(f, columns):
    """_rows() for an open text file (it takes a path)."""
    reader = csv.reader(f)
    first = next(reader, None)
    if first is None:
        return
    header = [c.strip().upper() for c in first]
    keys = header if "CODE" in header else columns
    if keys is columns:
        yield dict(zip(keys, (c.strip() for c in first)))
    for row in reader:
        if row:
            yield dict(zip(keys, (c.strip() for c in row)))


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def rate_changes(old_rates, new_rates):
    """Lines like 'Seattle (1726): 10.55% -> 10.75%' for codes whose rate changed or are new."""
    def load(path):
        return {r["CODE"].zfill(4): r for r in _rows(path, RATES_COLUMNS)} if path else {}
    old, new = load(old_rates), load(new_rates)
    lines = []
    for code in sorted(new):
        n = new[code]
        o = old.get(code)
        if o is None:
            lines.append(f"{n['NAME'].title()} ({code}): new, {pct(n['RATE'])}")
        elif Decimal(o["RATE"]) != Decimal(n["RATE"]):
            lines.append(f"{n['NAME'].title()} ({code}): {pct(o['RATE'])} -> {pct(n['RATE'])}")
    for code in sorted(set(old) - set(new)):
        lines.append(f"{old[code]['NAME'].title()} ({code}): removed")
    return lines


def pct(rate):
    return f"{(Decimal(rate) * 100).normalize():f}%"


def update(folder=DEFAULT_DOR_DIR, today=None, get=fetch, dry_run=False, log=print):
    """Bring folder up to date. Returns the summary lines (also passed to log)."""
    folder = Path(folder)
    today = today or date.today()
    current = quarter_of(today)
    wanted = [current, next_quarter(current)]
    links = find_links(get(PAGE).decode("utf-8", "replace"))
    if current not in links or "rates" not in links[current] or "zip4" not in links[current]:
        raise RuntimeError(f"DOR's page has no rate files for the current quarter {quarter_name(current)}")

    summary = []
    previous_rates = _existing(folder, "Rates", current)
    for q in wanted:
        files = links.get(q, {})
        if "rates" not in files or "zip4" not in files:
            summary.append(f"{quarter_name(q)}: not posted yet")
            continue
        rates_path = folder / f"Rates_{quarter_name(q)}.csv"
        zip5_path = folder / f"Zip5_{quarter_name(q)}.csv"
        rates_text = unzip_csv(get(files["rates"]))
        zip5 = zip5_rows(unzip_csv(get(files["zip4"])))
        if not dry_run:
            folder.mkdir(parents=True, exist_ok=True)
            rates_path.write_text(rates_text.replace("\r\n", "\n"), encoding="utf-8")
            write_csv(zip5_path, ZIP5_COLUMNS, zip5)
        summary.append(f"{quarter_name(q)}: {rates_path.name} and {zip5_path.name} ({len(zip5)} ZIP codes)")
        if not dry_run and previous_rates and previous_rates != rates_path:
            changes = rate_changes(previous_rates, rates_path)
            summary.append(f"  rate changes from {previous_rates.stem[6:]}: {len(changes) or 'none'}")
            summary.extend("  " + c for c in changes)
        previous_rates = rates_path if not dry_run else previous_rates

    for old in sorted(folder.glob("*.csv")):
        q = _quarter_in_name(old.name)
        if q and q < current:
            summary.append(f"removed {old.name} (quarter ended)")
            if not dry_run:
                old.unlink()
    for line in summary:
        log(line)
    return summary


def _quarter_in_name(name):
    m = re.fullmatch(r"(?:Rates|Zip5)_(\d\d)Q([1-4])\.csv", name, flags=re.IGNORECASE)
    return (int(m.group(1)), int(m.group(2))) if m else None


def _existing(folder, kind, before):
    """The newest existing Rates file for a quarter before `before`, or for `before` itself."""
    found = sorted((q, p) for p in Path(folder).glob(f"{kind}_*.csv")
                   if (q := _quarter_in_name(p.name)) and q <= before)
    return found[-1][1] if found else None


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--folder", default=str(DEFAULT_DOR_DIR), help="where to write the files (default: dor-files/)")
    p.add_argument("--dry-run", action="store_true", help="download and check, but don't write anything")
    args = p.parse_args(argv)
    try:
        update(args.folder, dry_run=args.dry_run)
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
