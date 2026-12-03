"""Partial refunds with tax (backend/refund_api.py), with a fake Stripe client."""

import hashlib
import hmac
import json
import time
import unittest

from backend.account_store import MemoryStore
from backend.refund_api import create_credit_note, handle_refund, RefundError, tax_for_credit
from backend.settings_api import signed_payload

SECRET = "absec_test"

# A $200 Seattle line taxed $13.00 state + $8.10 local, as Stripe returns it.
LINE = {"id": "il_1", "description": "Consulting", "amount": 20000, "taxes": [
    {"amount": 1300, "taxable_amount": 20000, "tax_rate_details": {"tax_rate": "txr_state"}},
    {"amount": 810, "taxable_amount": 20000, "tax_rate_details": {"tax_rate": "txr_local"}},
]}


class FakeStripe:
    def __init__(self, status="paid"):
        self.invoice = {"id": "in_1", "status": status, "currency": "usd"}
        self.created = []
        self.v1 = self.invoices = self.line_items = self.credit_notes = self

    def retrieve(self, invoice_id):
        return dict(self.invoice)

    def list(self, invoice_id, params):
        return type("Page", (), {"auto_paging_iter": lambda _: iter([dict(LINE)])})()

    def create(self, params):
        self.created.append(params)
        return {"id": "cn_1"}


class TaxShareTest(unittest.TestCase):
    def test_fifty_of_two_hundred_gives_back_a_quarter_of_each_tax(self):
        amounts = tax_for_credit(LINE, 5000)
        self.assertEqual([(a["amount"], a["taxable_amount"], a["tax_rate"]) for a in amounts],
                         [(325, 5000, "txr_state"), (203, 5000, "txr_local")])     # 202.5 rounds up

    def test_the_whole_line_gives_back_all_of_its_tax(self):
        self.assertEqual([a["amount"] for a in tax_for_credit(LINE, 20000)], [1300, 810])

    def test_older_api_shape(self):
        line = {"tax_amounts": [{"amount": 1055, "taxable_amount": 10000, "tax_rate": "txr_a"}]}
        self.assertEqual(tax_for_credit(line, 1000), [{"amount": 106, "taxable_amount": 1000, "tax_rate": "txr_a"}])


class CreditNoteTest(unittest.TestCase):
    def test_paid_invoice_refund_to_card(self):
        client = FakeStripe("paid")
        reply = create_credit_note(client, "in_1", "il_1", 5000, "product_unsatisfactory", "refund")
        self.assertEqual(reply, {"credit_note": "cn_1", "amount": 5000, "tax": 528, "total": 5528})
        params = client.created[0]
        self.assertEqual(params["refund_amount"], 5528)
        self.assertEqual(params["lines"][0]["type"], "invoice_line_item")
        self.assertEqual(params["lines"][0]["amount"], 5000)
        self.assertEqual(sum(t["amount"] for t in params["lines"][0]["tax_amounts"]), 528)

    def test_open_invoice_just_lowers_what_is_due(self):
        client = FakeStripe("open")
        create_credit_note(client, "in_1", "il_1", 5000, "order_change", "")
        self.assertNotIn("refund_amount", client.created[0])
        self.assertNotIn("credit_amount", client.created[0])

    def test_bad_requests_are_refused_before_calling_stripe(self):
        for args in [("il_1", 0, "order_change", "refund"), ("il_1", 20001, "order_change", "refund"),
                     ("il_9", 100, "order_change", "refund"), ("il_1", 100, "because", "refund"),
                     ("il_1", 100, "order_change", "somewhere")]:
            client = FakeStripe("paid")
            with self.subTest(args=args), self.assertRaises(RefundError):
                create_credit_note(client, "in_1", *args)
            self.assertEqual(client.created, [])
        with self.assertRaises(RefundError):
            create_credit_note(FakeStripe("draft"), "in_1", "il_1", 100, "order_change", "")


class HttpTest(unittest.TestCase):
    def setUp(self):
        self.store = MemoryStore()
        self.store.installed("acct_1")
        self.client = FakeStripe("paid")
        self.modes = []

    def client_for(self, account_id, livemode):
        self.modes.append((account_id, livemode))
        return None if livemode else self.client

    def call(self, path, body, fields, account="acct_1"):
        body = {**body, "user_id": "usr_1", "account_id": account}
        t = int(time.time())
        payload = signed_payload(fields, body)
        mac = hmac.new(SECRET.encode(), f"{t}.{payload}".encode(), hashlib.sha256).hexdigest()
        return handle_refund(path, json.dumps(body).encode(), f"t={t},v1={mac}", self.store, SECRET, self.client_for)

    def test_lines_then_create(self):
        status, data = self.call("/refund/lines", {"invoice_id": "in_1", "livemode": False}, ("invoice_id", "livemode"))
        self.assertEqual(status, 200)
        self.assertEqual((data["status"], data["lines"][0]["tax"]), ("paid", 2110))
        body = {"invoice_id": "in_1", "line_id": "il_1", "amount": 5000, "reason": "order_change",
                "settle": "credit", "livemode": False}
        status, data = self.call("/refund/create", body, tuple(body))
        self.assertEqual((status, data["total"]), (200, 5528))
        self.assertEqual(self.client.created[0]["credit_amount"], 5528)
        self.assertEqual(self.modes[-1], ("acct_1", False))

    def test_unsigned_other_account_or_live_mode_off_are_refused(self):
        body = {"invoice_id": "in_1", "livemode": False}
        self.assertEqual(self.call("/refund/lines", body, ("invoice_id",))[0], 401)     # livemode not signed
        self.assertEqual(self.call("/refund/lines", body, tuple(body), account="acct_2")[0], 404)
        status, data = self.call("/refund/lines", {**body, "livemode": True}, tuple(body))
        self.assertEqual(status, 400)
        self.assertIn("live mode", data["error"])


if __name__ == "__main__":
    unittest.main()
