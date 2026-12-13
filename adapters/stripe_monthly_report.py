"""Monthly sales tax report from Stripe invoices.

Every invoice the engine taxes carries a small record in its metadata (see
record_for() in stripe_invoice_tax.py): the state, the state's location code (for
Washington the DOR location code), the gross and taxable amounts, and the state and
local tax. This module adds those up for one month, per state and location, which
is what a state return asks for (Washington's excise tax return: the state part on
the total, and the local part per location code).

An invoice counts in the month it was finalized (sent or charged), which is when
the sale is reported. Drafts and voided invoices are left out.

A credit note (a refund or credit on a finalized invoice) counts in the month it
was issued: its amount and the tax it gives back are taken off the invoice's
location, even when the invoice itself was in an earlier month. Voided credit
notes are left out.
"""

import calendar
import csv
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .stripe_invoice_tax import NOTE_KEY, PROBLEM_KEY, RECORD_PREFIX, plain

REPORTED = {"open", "paid", "uncollectible"}     # finalized; "void" and "draft" are not sales


@dataclass
class LocationTotal:
    state: str
    location: str           # the state's location code (WA: DOR's), or "" when the rate came from the ZIP table
    jurisdiction: str
    invoices: int = 0
    gross_cents: int = 0
    taxable_cents: int = 0
    state_tax_cents: int = 0
    local_tax_cents: int = 0
    credit_notes: int = 0


@dataclass
class MonthlyReport:
    year: int
    month: int
    rows: list = field(default_factory=list)          # LocationTotal, sorted by state and location
    untracked: list = field(default_factory=list)     # ids of finalized invoices without our record


def month_range(year, month):
    """(start, end) of the month as Unix timestamps, UTC."""
    start = datetime(year, month, 1, tzinfo=timezone.utc)
    days = calendar.monthrange(year, month)[1]
    end = start.replace(day=days, hour=23, minute=59, second=59)
    return int(start.timestamp()), int(end.timestamp()) + 1


def finalized_at(invoice):
    return ((invoice.get("status_transitions") or {}).get("finalized_at")) or None


def record_of(invoice):
    """The engine's record on an invoice (record_for() in stripe_invoice_tax.py), without the prefix."""
    return {k[len(RECORD_PREFIX):]: v for k, v in (invoice.get("metadata") or {}).items()
            if k.startswith(RECORD_PREFIX) and k not in (PROBLEM_KEY, NOTE_KEY)}


def build_report(invoices, year, month, state=None, credit_notes=()):
    """Add up the invoices finalized in the month, less the credit notes issued in it.

    invoices and credit_notes: dicts or Stripe objects. A credit note needs its
    invoice expanded (see fetch_credit_notes()) to know the invoice's location.
    """
    start, end = month_range(year, month)
    totals, untracked = {}, []

    def row_for(meta):
        if state and meta.get("state", "").upper() != state.upper():
            return None
        key = (meta.get("state", ""), meta.get("location", ""), meta.get("jurisdiction", ""))
        return totals.setdefault(key, LocationTotal(*key))

    for inv in map(plain, invoices):
        when = finalized_at(inv)
        if inv.get("status") not in REPORTED or not when or not (start <= when < end):
            continue
        meta = record_of(inv)
        if not meta:
            untracked.append(inv["id"])
            continue
        row = row_for(meta)
        if row is None:
            continue
        row.invoices += 1
        row.gross_cents += int(meta.get("gross_cents", 0))
        row.taxable_cents += int(meta.get("taxable_cents", 0))
        row.state_tax_cents += int(meta.get("state_tax_cents", 0))
        row.local_tax_cents += int(meta.get("local_tax_cents", 0))

    for note in map(plain, credit_notes):
        if note.get("status") == "void" or not (start <= (note.get("created") or 0) < end):
            continue
        invoice = note.get("invoice")
        meta = record_of(invoice) if isinstance(invoice, dict) else {}
        if not meta:
            untracked.append(note["id"])
            continue
        row = row_for(meta)
        if row is None:
            continue
        credit = credited(note, meta)
        row.credit_notes += 1
        row.gross_cents -= credit["gross"]
        row.taxable_cents -= credit["taxable"]
        row.state_tax_cents -= credit["state"]
        row.local_tax_cents -= credit["local"]

    rows = sorted(totals.values(), key=lambda r: (r.state, r.location, r.jurisdiction))
    return MonthlyReport(year, month, rows, untracked)


def credited(note, meta):
    """What a credit note takes back, in cents: gross, taxable, state tax and local tax.

    The tax is split by each tax rate's jurisdiction level when Stripe gives the
    tax rates (expanded). Otherwise it is split like the invoice's own tax.
    """
    taxes = note.get("total_taxes") or []
    gross = note.get("total_excluding_tax")
    if gross is None:
        gross = note.get("subtotal", 0)
    total_tax = sum(t.get("amount", 0) for t in taxes)
    levels, extra = [], []
    for t in taxes:
        rate = (t.get("tax_rate_details") or {}).get("tax_rate")
        levels.append(rate.get("jurisdiction_level") if isinstance(rate, dict) else None)
        # Tennessee's single article tax is a second state-level tax on part of the same sale.
        extra.append(isinstance(rate, dict) and "single article" in (rate.get("display_name") or ""))
    if taxes and all(levels):
        state = sum(t.get("amount", 0) for t, lv in zip(taxes, levels) if lv == "state")
        taxable = sum(t.get("taxable_amount") or 0 for t, lv, x in zip(taxes, levels, extra) if lv == "state" and not x)
        return {"gross": gross, "taxable": taxable, "state": state, "local": total_tax - state}
    inv_state, inv_local = int(meta.get("state_tax_cents", 0)), int(meta.get("local_tax_cents", 0))
    inv_tax, inv_taxable = inv_state + inv_local, int(meta.get("taxable_cents", 0))
    if not inv_tax:
        return {"gross": gross, "taxable": 0, "state": 0, "local": 0}
    state = round(total_tax * inv_state / inv_tax)
    return {"gross": gross, "taxable": round(inv_taxable * total_tax / inv_tax),
            "state": state, "local": total_tax - state}


def fetch_invoices(client, year, month):
    """Invoices that could have been finalized in the month (created up to 60 days before it)."""
    start, end = month_range(year, month)
    params = {"created": {"gte": start - 60 * 86400, "lt": end}, "limit": 100}
    return client.v1.invoices.list(params).auto_paging_iter()


def fetch_credit_notes(client, year, month):
    """Credit notes created in the month, with their invoice and tax rates expanded."""
    start, end = month_range(year, month)
    params = {"limit": 100, "expand": ["data.invoice", "data.total_taxes.tax_rate_details.tax_rate"]}
    for note in map(plain, client.v1.credit_notes.list(params).auto_paging_iter()):
        created = note.get("created") or 0
        if created < start:
            break           # newest first: the rest are older
        if created < end:
            yield note


COLUMNS = ["state", "location_code", "location", "invoices", "credit_notes", "gross_sales", "taxable_sales",
           "state_tax", "local_tax", "total_tax"]


def dollars(cents):
    return f"{cents / 100:.2f}"


def write_csv(report, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for r in report.rows:
            w.writerow([r.state, r.location, r.jurisdiction, r.invoices, r.credit_notes, dollars(r.gross_cents),
                        dollars(r.taxable_cents), dollars(r.state_tax_cents), dollars(r.local_tax_cents),
                        dollars(r.state_tax_cents + r.local_tax_cents)])


def format_report(report):
    out = [f"Sales tax report for {report.year}-{report.month:02d}", ""]
    out.append(f"{'Code':<6}{'Location':<28}{'Inv':>4}{'Gross':>12}{'Taxable':>12}{'State tax':>11}{'Local tax':>11}")
    for r in report.rows:
        name = (r.jurisdiction or "-")[:27]
        out.append(f"{r.location or '-':<6}{name:<28}{r.invoices:>4}{dollars(r.gross_cents):>12}"
                   f"{dollars(r.taxable_cents):>12}{dollars(r.state_tax_cents):>11}{dollars(r.local_tax_cents):>11}")
    t = lambda attr: sum(getattr(r, attr) for r in report.rows)
    out.append(f"{'':<6}{'TOTAL':<28}{t('invoices'):>4}{dollars(t('gross_cents')):>12}"
               f"{dollars(t('taxable_cents')):>12}{dollars(t('state_tax_cents')):>11}{dollars(t('local_tax_cents')):>11}")
    if any(not r.location for r in report.rows):
        out.append("\nRows without a location code were taxed by ZIP code only (no street address);"
                   " check their location before filing.")
    if report.untracked:
        out.append(f"\n{len(report.untracked)} finalized invoice(s) or credit note(s) have no tax record from"
                   f" this engine (taxed before the record existed, or not by this engine):"
                   f" {', '.join(report.untracked[:10])}")
    credits = sum(r.credit_notes for r in report.rows)
    if credits:
        out.append(f"\nIncludes {credits} credit note(s) issued this month, taken off their invoice's location.")
    return "\n".join(out)
