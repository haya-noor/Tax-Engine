"""Monthly report from invoice records (adapters/stripe_monthly_report.py)."""

import csv
import os
import tempfile
import unittest

from adapters.stripe_monthly_report import build_report, fetch_credit_notes, format_report, month_range, write_csv

NOV_START, NOV_END = month_range(2026, 11)


def invoice(id_, status="paid", when=NOV_START + 3600, **record):
    meta = {"tax_engine_" + k: str(v) for k, v in record.items()}
    return {"id": id_, "status": status, "status_transitions": {"finalized_at": when}, "metadata": meta}


BELLEVUE = dict(state="WA", location="1704", jurisdiction="BELLEVUE RTA (1704)")


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.invoices = [
            invoice("in_1", **BELLEVUE, gross_cents=6200, taxable_cents=6200, state_tax_cents=403, local_tax_cents=236),
            invoice("in_2", status="open", **BELLEVUE, gross_cents=1000, taxable_cents=500,
                    state_tax_cents=33, local_tax_cents=19),
            invoice("in_3", state="WA", location="1726", jurisdiction="SEATTLE (1726)", gross_cents=10000,
                    taxable_cents=10000, state_tax_cents=650, local_tax_cents=405),
            invoice("in_void", status="void", **BELLEVUE, gross_cents=999, taxable_cents=999,
                    state_tax_cents=1, local_tax_cents=1),
            invoice("in_draft", status="draft", when=None, **BELLEVUE, gross_cents=1, taxable_cents=1,
                    state_tax_cents=1, local_tax_cents=1),
            invoice("in_oct", when=NOV_START - 10, **BELLEVUE, gross_cents=1, taxable_cents=1,
                    state_tax_cents=1, local_tax_cents=1),
            invoice("in_or", state="OR", location="", jurisdiction="PORTLAND", gross_cents=500, taxable_cents=0,
                    state_tax_cents=0, local_tax_cents=0),
            {"id": "in_old", "status": "paid", "status_transitions": {"finalized_at": NOV_START + 5}, "metadata": {}},
            # Sent without tax: only a problem note, no record.
            {"id": "in_noaddr", "status": "open", "status_transitions": {"finalized_at": NOV_START + 6},
             "metadata": {"tax_engine_problem": "No tax added: no address"}},
        ]

    def test_totals_per_location(self):
        report = build_report(self.invoices, 2026, 11, state="WA")
        rows = {r.location: r for r in report.rows}
        self.assertEqual(set(rows), {"1704", "1726"})
        bellevue = rows["1704"]
        self.assertEqual((bellevue.invoices, bellevue.gross_cents, bellevue.taxable_cents), (2, 7200, 6700))
        self.assertEqual((bellevue.state_tax_cents, bellevue.local_tax_cents), (436, 255))
        self.assertEqual(report.untracked, ["in_old", "in_noaddr"])

    def test_all_states(self):
        report = build_report(self.invoices, 2026, 11)
        self.assertEqual([r.state for r in report.rows], ["OR", "WA", "WA"])

    def test_outputs(self):
        report = build_report(self.invoices, 2026, 11, state="WA")
        text = format_report(report)
        self.assertIn("BELLEVUE RTA (1704)", text)
        self.assertIn("in_old", text)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "nov.csv")
            write_csv(report, path)
            with open(path, newline="") as f:
                rows = list(csv.DictReader(f))
        self.assertEqual(rows[0]["location_code"], "1704")
        self.assertEqual(rows[0]["total_tax"], "6.91")


def rate(level):
    return {"tax_rate_details": {"tax_rate": {"id": "txr_" + level, "jurisdiction_level": level}}}


def credit_note(id_, inv, created=NOV_START + 7200, status="issued", gross=5000, taxes=()):
    return {"id": id_, "status": status, "created": created, "invoice": inv,
            "total_excluding_tax": gross, "total_taxes": list(taxes)}


SEATTLE = dict(state="WA", location="1726", jurisdiction="SEATTLE (1726)")


class CreditNoteTest(unittest.TestCase):
    """A refund or credit counts in the month it was issued, off its invoice's location."""

    def setUp(self):
        # Seattle, October: $100 taxed $10.55 (6.50 state, 4.05 local).
        self.oct_invoice = invoice("in_oct", when=NOV_START - 86400, **SEATTLE, gross_cents=10000,
                                   taxable_cents=10000, state_tax_cents=650, local_tax_cents=405)
        self.nov_invoice = invoice("in_nov", **SEATTLE, gross_cents=20000, taxable_cents=20000,
                                   state_tax_cents=1300, local_tax_cents=810)

    def test_half_refund_of_an_earlier_invoice(self):
        note = credit_note("cn_1", self.oct_invoice, taxes=[
            {"amount": 325, "taxable_amount": 5000, **rate("state")},
            {"amount": 203, "taxable_amount": 5000, **rate("city")},
        ])
        report = build_report([self.oct_invoice, self.nov_invoice], 2026, 11, credit_notes=[note])
        [row] = report.rows
        self.assertEqual((row.invoices, row.credit_notes), (1, 1))
        self.assertEqual((row.gross_cents, row.taxable_cents), (15000, 15000))
        self.assertEqual((row.state_tax_cents, row.local_tax_cents), (1300 - 325, 810 - 203))
        self.assertIn("1 credit note(s)", format_report(report))

    def test_tax_rates_not_expanded_split_like_the_invoice(self):
        note = credit_note("cn_2", self.nov_invoice, taxes=[
            {"amount": 1055, "taxable_amount": 10000, "tax_rate_details": {"tax_rate": "txr_a"}},
        ], gross=10000)
        [row] = build_report([self.nov_invoice], 2026, 11, credit_notes=[note]).rows
        self.assertEqual((row.taxable_cents, row.state_tax_cents, row.local_tax_cents), (10000, 650, 405))

    def test_void_other_month_and_unknown_invoices_are_left_out(self):
        notes = [
            credit_note("cn_void", self.nov_invoice, status="void", taxes=[{"amount": 1, **rate("state")}]),
            credit_note("cn_dec", self.nov_invoice, created=NOV_END + 10, taxes=[{"amount": 1, **rate("state")}]),
            credit_note("cn_other", {"id": "in_x", "metadata": {}}),
        ]
        report = build_report([self.nov_invoice], 2026, 11, credit_notes=notes)
        [row] = report.rows
        self.assertEqual((row.credit_notes, row.state_tax_cents), (0, 1300))
        self.assertEqual(report.untracked, ["cn_other"])

    def test_fetch_stops_at_the_month_start(self):
        notes = [{"id": "cn_dec", "created": NOV_END + 5}, {"id": "cn_nov", "created": NOV_START + 5},
                 {"id": "cn_oct", "created": NOV_START - 5}, {"id": "cn_sep", "created": NOV_START - 99999}]

        class Client:
            class v1:
                class credit_notes:
                    @staticmethod
                    def list(params):
                        Client.params = params
                        return type("Page", (), {"auto_paging_iter": lambda self: iter(notes)})()

        found = [n["id"] for n in fetch_credit_notes(Client, 2026, 11)]
        self.assertEqual(found, ["cn_nov"])
        self.assertIn("data.invoice", Client.params["expand"])


if __name__ == "__main__":
    unittest.main()
