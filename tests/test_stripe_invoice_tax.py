"""Stripe adapter tests, using a fake Stripe client (no network, no stripe package)."""

import unittest
from decimal import Decimal
from pathlib import Path

from adapters.stripe_invoice_tax import (NoTaxAddressError, add_tax_to_invoice, handle_event, line_category,
                                        tax_amounts_for)
from taxengine import TaxEngine

FIXTURES = Path(__file__).parent / "fixtures" / "rates"


class StripeLike(dict):
    """Behaves like a stripe.StripeObject: item access and to_dict(), but no .get()."""

    def __getattribute__(self, name):
        if name == "get":
            raise AttributeError("'get' is a dict method, but this is not a dict")
        return super().__getattribute__(name)

    def to_dict(self):
        return dict(self)


class FakePage(list):
    def auto_paging_iter(self):
        return iter(self)


class FakeStripe:
    """Just enough of stripe.StripeClient().v1.invoices for the adapter."""

    def __init__(self, invoice, lines):
        self.invoice, self.lines, self.updates, self.records = invoice, lines, {}, []
        self.invoice_item_metadata = {}
        self.product_data = {}
        self.customer_invoices, self.invoice_lists = [invoice], []
        self.v1 = self
        self.invoices = self
        self.line_items = self
        self.invoice_items = self
        self.products = self

    def retrieve(self, object_id):
        if object_id.startswith("prod_"):
            return StripeLike({"id": object_id, "metadata": {}, "tax_code": None, **self.product_data.get(object_id, {})})
        if object_id.startswith("ii_"):
            return StripeLike({"id": object_id, "metadata": self.invoice_item_metadata.get(object_id, {})})
        return StripeLike(self.invoice)

    def list(self, invoice_id_or_params, params=None):
        if params is None:      # invoices.list({"customer": ..., "status": "draft"})
            self.invoice_lists.append(invoice_id_or_params)
            return FakePage(StripeLike(invoice) for invoice in self.customer_invoices)
        return FakePage(StripeLike(line) for line in self.lines)

    def update(self, invoice_id, line_id_or_params, params=None):
        if params is None and "automatic_tax" in line_id_or_params:     # invoices.update(id, {"automatic_tax": ...})
            self.invoice["automatic_tax"] = line_id_or_params["automatic_tax"]
            return
        if params is None:      # invoices.update(invoice_id, {"metadata": ...})
            self.records.append(line_id_or_params["metadata"])
            self.invoice.setdefault("metadata", {}).update(line_id_or_params["metadata"])
            return
        self.updates[line_id_or_params] = params["tax_amounts"]


def chicago_invoice(**changes):
    invoice = {"id": "in_1", "status": "draft", "customer_shipping": None,
               "customer_address": {"postal_code": "60601", "state": "IL", "country": "US"}}
    invoice.update(changes)
    return invoice


class StripeAdapterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = TaxEngine(FIXTURES)

    def test_one_tax_amount_per_layer_adding_up_to_the_total(self):
        result = self.engine.calculate("60601", "59.99")
        amounts = tax_amounts_for(result)
        self.assertEqual([a["tax_rate_data"]["jurisdiction_level"] for a in amounts],
                         ["state", "county", "city", "district"])
        self.assertEqual(sum(a["amount"] for a in amounts), 630)   # 59.99 x 10.5% = 6.30
        self.assertEqual(amounts[0]["taxable_amount"], 5999)
        self.assertEqual(amounts[0]["tax_rate_data"]["percentage"], 6.25)

    def test_layers_rounding_is_balanced(self):
        result = self.engine.calculate("60601", "1.00")
        self.assertEqual(result.total_tax, Decimal("0.11"))                 # 1.00 x 10.5% = 0.105
        self.assertEqual(sum(l.tax for l in result.layers), Decimal("0.10"))  # layers round to 0.06+0.02+0.01+0.01
        self.assertEqual(sum(l.tax for l in result.balanced_layers()), Decimal("0.11"))

    def test_sets_tax_on_each_line_after_discounts(self):
        lines = [{"id": "il_1", "amount": 10000, "discount_amounts": [{"amount": 2000}]},
                 {"id": "il_2", "amount": 5000, "discount_amounts": []},
                 {"id": "il_3", "amount": -500}]
        fake = FakeStripe(chicago_invoice(), lines)
        total = add_tax_to_invoice(fake, self.engine, "in_1")
        self.assertEqual(sum(a["amount"] for a in fake.updates["il_1"]), 840)   # 80.00 x 10.5%
        self.assertEqual(sum(a["amount"] for a in fake.updates["il_2"]), 525)
        self.assertNotIn("il_3", fake.updates)
        self.assertEqual(total, 1365)

    def test_shipping_address_wins_over_billing(self):
        invoice = chicago_invoice(customer_shipping={"address": {"postal_code": "02108", "state": "MA", "country": "US"}})
        fake = FakeStripe(invoice, [{"id": "il_1", "amount": 5000}])
        self.assertEqual(add_tax_to_invoice(fake, self.engine, "in_1"), 313)

    def test_states_we_dont_collect_in_get_no_tax(self):
        engine = TaxEngine(FIXTURES, collect_in={"MA"})
        fake = FakeStripe(chicago_invoice(), [{"id": "il_1", "amount": 5000}])
        self.assertEqual(add_tax_to_invoice(fake, engine, "in_1"), 0)
        self.assertEqual(fake.updates, {})

    def test_refuses_finalized_invoices_and_missing_addresses(self):
        with self.assertRaises(ValueError):
            add_tax_to_invoice(FakeStripe(chicago_invoice(status="open"), []), self.engine, "in_1")
        with self.assertRaises(NoTaxAddressError):
            add_tax_to_invoice(FakeStripe(chicago_invoice(customer_address=None), []), self.engine, "in_1")


class StripeCategoriesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = TaxEngine(FIXTURES)

    def seattle_invoice(self):
        return chicago_invoice(customer_address={"postal_code": "98101", "state": "WA", "country": "US"})

    def test_categories_and_shipping_from_metadata(self):
        lines = [{"id": "il_shirt", "amount": 4500, "metadata": {"tax_category": "clothing"}},
                 {"id": "il_bread", "amount": 500, "metadata": {"tax_category": "food_and_food_ingredients"}},
                 {"id": "il_ship", "amount": 800, "metadata": {"tax_category": "delivery_charges"}}]
        fake = FakeStripe(self.seattle_invoice(), lines)
        total = add_tax_to_invoice(fake, self.engine, "in_1")
        self.assertNotIn("il_bread", fake.updates)                                  # food exempt
        self.assertEqual(sum(a["amount"] for a in fake.updates["il_shirt"]), 475)    # 45.00 x 10.55%
        self.assertEqual(sum(a["amount"] for a in fake.updates["il_ship"]), 76)      # 90% of 8.00 x 10.55%
        self.assertEqual(fake.updates["il_ship"][0]["taxable_amount"], 720)
        self.assertEqual(total, 551)

    def test_category_falls_back_to_the_invoice_item(self):
        lines = [{"id": "il_1", "amount": 500, "metadata": {},
                  "parent": {"invoice_item_details": {"invoice_item": "ii_1"}}}]
        fake = FakeStripe(self.seattle_invoice(), lines)
        fake.invoice_item_metadata["ii_1"] = {"tax_category": "food_and_food_ingredients"}
        self.assertEqual(add_tax_to_invoice(fake, self.engine, "in_1"), 0)

    def product_line(self, product_id, amount=1000):
        return {"id": "il_1", "amount": amount, "metadata": {},
                "pricing": {"price_details": {"product": product_id}}}

    def test_category_from_the_product_tax_code(self):
        fake = FakeStripe(self.seattle_invoice(), [self.product_line("prod_rx")])
        fake.product_data["prod_rx"] = {"tax_code": "txcd_32020001"}         # Prescription Drugs
        self.assertEqual(add_tax_to_invoice(fake, self.engine, "in_1"), 0)
        self.assertEqual(line_category(fake, self.product_line("prod_rx")), "prescription_drugs")

    def test_product_metadata_wins_over_its_tax_code(self):
        fake = FakeStripe(self.seattle_invoice(), [])
        fake.product_data["prod_1"] = {"tax_code": "txcd_99999999", "metadata": {"tax_category": "candy"}}
        self.assertEqual(line_category(fake, self.product_line("prod_1")), "candy")

    def test_unlisted_tax_code_is_taxed_as_general(self):
        fake = FakeStripe(self.seattle_invoice(), [self.product_line("prod_x")])
        fake.product_data["prod_x"] = {"tax_code": "txcd_12345678"}
        self.assertEqual(add_tax_to_invoice(fake, self.engine, "in_1"), 106)   # 10.00 x 10.55%

    def test_codes_sst_does_not_define(self):
        fake = FakeStripe(self.seattle_invoice(), [])
        for code, category in [("txcd_00000000", "nontaxable"), ("txcd_10103001", "software_as_a_service_business"),
                               ("txcd_10304100", "digital_newspapers")]:
            fake.product_data["prod_1"] = {"tax_code": code}
            self.assertEqual(line_category(fake, self.product_line("prod_1")), category)

    def test_food_and_drink_codes(self):
        fake = FakeStripe(self.seattle_invoice(), [])
        for code, category in [("txcd_40040000", "food_and_food_ingredients"), ("txcd_40060003", "prepared_food"),
                               ("txcd_40100001", "candy"), ("txcd_40100002", "food_and_food_ingredients"),
                               ("txcd_41040002", "soft_drinks"), ("txcd_41030001", "bottled_water")]:
            fake.product_data["prod_1"] = {"tax_code": code}
            self.assertEqual(line_category(fake, self.product_line("prod_1")), category)

    def test_grocery_code_is_exempt_in_washington(self):
        fake = FakeStripe(self.seattle_invoice(), [self.product_line("prod_bread")])
        fake.product_data["prod_bread"] = {"tax_code": "txcd_40040000"}
        self.assertEqual(add_tax_to_invoice(fake, self.engine, "in_1"), 0)

    def test_older_price_shape_and_expanded_tax_code(self):
        fake = FakeStripe(self.seattle_invoice(), [])
        fake.product_data["prod_1"] = {"tax_code": {"id": "txcd_30011000"}}
        line = {"id": "il_1", "amount": 100, "metadata": {}, "price": {"product": "prod_1"}}
        self.assertEqual(line_category(fake, line), "clothing")


class WebhookEventTest(unittest.TestCase):
    """What the webhook does with each Stripe event."""

    @classmethod
    def setUpClass(cls):
        cls.engine = TaxEngine(FIXTURES)

    def event(self, type_, obj):
        return {"type": type_, "data": {"object": obj}}

    def test_item_added_to_draft_taxes_the_invoice(self):
        fake = FakeStripe(chicago_invoice(), [{"id": "il_1", "amount": 10000}])
        memo = {}
        note = handle_event(fake, self.engine, self.event("invoiceitem.created", {"id": "ii_1", "invoice": "in_1"}), memo)
        self.assertEqual(sum(a["amount"] for a in fake.updates["il_1"]), 1050)
        self.assertIn("10.50", note)
        # The write triggers another event; the same tax is not written twice.
        fake.updates.clear()
        handle_event(fake, self.engine, self.event("invoiceitem.updated", {"id": "ii_1", "invoice": "in_1"}), memo)
        self.assertEqual(fake.updates, {})

    def test_dashboard_edit_of_a_draft_retaxes_it(self):
        fake = FakeStripe(chicago_invoice(), [{"id": "il_1", "amount": 5100}])
        handle_event(fake, self.engine, self.event("invoice.updated", chicago_invoice()), {})
        self.assertEqual(fake.updates["il_1"][0]["taxable_amount"], 5100)

    def test_stripe_tax_draft_gets_a_problem_note_once(self):
        fake = FakeStripe(chicago_invoice(), [])
        event = self.event("invoice.updated", chicago_invoice(automatic_tax={"enabled": True}))
        self.assertIn("Stripe Tax is on", handle_event(fake, self.engine, event, {}))
        self.assertEqual(fake.updates, {})
        self.assertIn("Collect tax automatically", fake.records[0]["tax_engine_problem"])
        # The note's own invoice.updated event doesn't write it again.
        event["data"]["object"]["metadata"] = fake.records[0]
        handle_event(fake, self.engine, event, {})
        self.assertEqual(len(fake.records), 1)

    def test_new_stripe_tax_draft_is_switched_to_this_engine(self):
        fake = FakeStripe(chicago_invoice(automatic_tax={"enabled": True}), [{"id": "il_1", "amount": 10000}])
        event = self.event("invoice.created", chicago_invoice(automatic_tax={"enabled": True}))
        note = handle_event(fake, self.engine, event, {})
        self.assertEqual(fake.invoice["automatic_tax"], {"enabled": False})
        self.assertEqual(sum(a["amount"] for a in fake.updates["il_1"]), 1050)
        self.assertIn("10.50", note)
        self.assertNotIn("tax_engine_problem", fake.invoice.get("metadata") or {})

    def test_stale_tax_from_another_server_is_replaced(self):
        # This server last wrote the tax for $100; another one has since written the tax
        # for $1,000, which the line shows. The line is $100 again: its tax is rewritten.
        line = {"id": "il_1", "amount": 10000, "taxes": [{"amount": 10500, "taxable_amount": 100000}]}
        fake = FakeStripe(chicago_invoice(), [line])
        memo = {("in_1", "il_1"): sorted((a, 10000) for a in (625, 175, 125, 125))}
        handle_event(fake, self.engine, self.event("invoice.updated", chicago_invoice()), memo)
        self.assertEqual(sum(a["amount"] for a in fake.updates["il_1"]), 1050)

    def test_missing_address_is_noted_then_cleared_once_fixed(self):
        fake = FakeStripe(chicago_invoice(customer_address=None), [{"id": "il_1", "amount": 10000}])
        note = handle_event(fake, self.engine, self.event("invoice.updated", chicago_invoice()), {})
        self.assertIn("no tax added", note)
        self.assertIn("no US address", fake.invoice["metadata"]["tax_engine_problem"])
        fake.invoice["customer_address"] = {"postal_code": "60601", "state": "IL", "country": "US"}
        handle_event(fake, self.engine, self.event("invoice.updated", chicago_invoice()), {})
        self.assertEqual(fake.records[-1]["tax_engine_problem"], "")       # "" deletes the key in Stripe
        self.assertEqual(fake.records[-1]["tax_engine_state"], "IL")

    def test_customers_outside_the_us_get_no_tax(self):
        toronto = {"line1": "100 King St W", "postal_code": "M5X 1A9", "state": "ON", "country": "CA"}
        for invoice in (chicago_invoice(customer_address=toronto),
                        # billed in the US but shipped abroad: the shipping address decides
                        chicago_invoice(customer_shipping={"address": toronto})):
            with self.subTest(invoice.get("customer_shipping")):
                fake = FakeStripe(invoice, [{"id": "il_1", "amount": 10000}])
                note = handle_event(fake, self.engine, self.event("invoice.updated", invoice), {})
                self.assertIn("no tax added", note)
                self.assertIn("no US address", fake.invoice["metadata"]["tax_engine_problem"])
                self.assertEqual(fake.updates, {})

    def customer_updated(self, previous):
        event = self.event("customer.updated", {"id": "cus_1", "object": "customer"})
        event["data"]["previous_attributes"] = previous
        return event

    def test_address_change_retaxes_the_customers_drafts(self):
        # Stripe sends no invoice event when only the customer's address changes.
        fake = FakeStripe(chicago_invoice(customer_address=None), [{"id": "il_1", "amount": 10000}])
        note = handle_event(fake, self.engine, self.customer_updated({"address": None}), {})
        self.assertEqual(fake.invoice_lists, [{"customer": "cus_1", "status": "draft", "limit": 100}])
        self.assertIn("no US address", fake.invoice["metadata"]["tax_engine_problem"])
        fake.invoice["customer_address"] = {"postal_code": "60601", "state": "IL", "country": "US"}
        note = handle_event(fake, self.engine, self.customer_updated({"address": None}), {})
        self.assertIn("in_1: tax 10.50 (customer.updated)", note)
        self.assertEqual(sum(a["amount"] for a in fake.updates["il_1"]), 1050)
        self.assertEqual(fake.records[-1]["tax_engine_problem"], "")

    def test_shipping_change_retaxes_too(self):
        fake = FakeStripe(chicago_invoice(), [{"id": "il_1", "amount": 10000}])
        handle_event(fake, self.engine, self.customer_updated({"shipping": None}), {})
        self.assertIn("il_1", fake.updates)

    def test_other_customer_changes_are_ignored(self):
        fake = FakeStripe(chicago_invoice(), [{"id": "il_1", "amount": 10000}])
        self.assertIsNone(handle_event(fake, self.engine, self.customer_updated({"email": "old@example.com"}), {}))
        self.assertEqual(fake.invoice_lists, [])
        self.assertEqual(fake.updates, {})

    def test_address_change_skips_stripe_tax_drafts(self):
        fake = FakeStripe(chicago_invoice(automatic_tax={"enabled": True}), [{"id": "il_1", "amount": 10000}])
        self.assertIsNone(handle_event(fake, self.engine, self.customer_updated({"address": None}), {}))
        self.assertEqual(fake.updates, {})

    def test_unknown_zip_is_noted(self):
        fake = FakeStripe(chicago_invoice(customer_address={"postal_code": "00000", "state": "IL", "country": "US"}),
                          [{"id": "il_1", "amount": 10000}])
        handle_event(fake, self.engine, self.event("invoice.updated", chicago_invoice()), {})
        self.assertIn("Check the customer's ZIP code", fake.invoice["metadata"]["tax_engine_problem"])

    def test_item_without_invoice_is_ignored(self):
        fake = FakeStripe(chicago_invoice(), [])
        self.assertIsNone(handle_event(fake, self.engine, self.event("invoiceitem.created", {"id": "ii_1", "invoice": None}), {}))

    def test_finalized_invoice_is_left_alone(self):
        fake = FakeStripe(chicago_invoice(status="open"), [{"id": "il_1", "amount": 10000}])
        note = handle_event(fake, self.engine, self.event("invoiceitem.updated", {"id": "ii_1", "invoice": "in_1"}), {})
        self.assertIn("draft", note)
        self.assertEqual(fake.updates, {})

    def test_stripe_tax_invoice_is_left_alone(self):
        fake = FakeStripe(chicago_invoice(automatic_tax={"enabled": True}), [{"id": "il_1", "amount": 10000}])
        note = handle_event(fake, self.engine, self.event("invoiceitem.created", {"id": "ii_1", "invoice": "in_1"}), {})
        self.assertIn("Collect tax automatically", note)
        self.assertEqual(fake.updates, {})

    def test_tax_already_right_is_not_written_again(self):
        # Writing tax makes Stripe send another event; skipping a no-op update stops the loop.
        line = {"id": "il_1", "amount": 10000,
                "taxes": [{"amount": a, "taxable_amount": 10000} for a in (625, 175, 125, 125)]}
        fake = FakeStripe(chicago_invoice(), [line])
        handle_event(fake, self.engine, self.event("invoiceitem.updated", {"id": "ii_1", "invoice": "in_1"}), {})
        self.assertEqual(fake.updates, {})

    def test_tax_no_longer_due_is_removed(self):
        line = {"id": "il_1", "amount": 500, "metadata": {"tax_category": "food_and_food_ingredients"},
                "taxes": [{"amount": 53, "taxable_amount": 500}]}
        fake = FakeStripe(chicago_invoice(customer_address={"postal_code": "98101", "state": "WA", "country": "US"}),
                          [line])
        handle_event(fake, self.engine, self.event("invoiceitem.updated", {"id": "ii_1", "invoice": "in_1"}), {})
        self.assertEqual(fake.updates["il_1"], "")


class InvoiceRecordTest(unittest.TestCase):
    """The record each taxed invoice carries for the monthly report."""

    def test_record_is_written_once(self):
        lines = [{"id": "il_shirt", "amount": 4500, "metadata": {"tax_category": "clothing"}},
                 {"id": "il_bread", "amount": 500, "metadata": {"tax_category": "food_and_food_ingredients"}}]
        fake = FakeStripe(chicago_invoice(customer_address={"postal_code": "98101", "state": "WA", "country": "US"}),
                          lines)
        engine = TaxEngine(FIXTURES)
        add_tax_to_invoice(fake, engine, "in_1")
        record = fake.records[-1]
        self.assertEqual(record["tax_engine_state"], "WA")
        self.assertEqual(record["tax_engine_gross_cents"], "5000")
        self.assertEqual(record["tax_engine_taxable_cents"], "4500")
        self.assertEqual(int(record["tax_engine_state_tax_cents"]) + int(record["tax_engine_local_tax_cents"]), 475)
        self.assertEqual(record["tax_engine_location"], "")        # ZIP table: no DOR code
        add_tax_to_invoice(fake, engine, "in_1")                   # same again: nothing new to write
        self.assertEqual(len(fake.records), 1)

    def seattle(self, lines):
        return FakeStripe(chicago_invoice(customer_address={"postal_code": "98101", "state": "WA", "country": "US"}),
                          lines)

    def test_note_says_which_lines_are_exempt_and_where(self):
        fake = self.seattle([{"id": "il_shirt", "amount": 4500, "description": "T-shirt",
                              "metadata": {"tax_category": "clothing"}},
                             {"id": "il_bread", "amount": 500, "description": "Bread",
                              "metadata": {"tax_category": "food_and_food_ingredients"}}])
        add_tax_to_invoice(fake, TaxEngine(FIXTURES), "in_1")
        self.assertEqual(fake.invoice["metadata"]["tax_engine_note"],
                         "Not taxed: Bread (food and food ingredients) is exempt in Washington.")

    def test_note_names_states_the_business_does_not_collect_in(self):
        fake = FakeStripe(chicago_invoice(), [{"id": "il_1", "amount": 5000, "description": "Lamp"}])
        add_tax_to_invoice(fake, TaxEngine(FIXTURES, collect_in={"MA"}), "in_1")
        self.assertEqual(fake.invoice["metadata"]["tax_engine_note"],
                         "Not taxed: the app isn't set to collect tax in Illinois (App settings).")

    def test_note_is_removed_once_every_line_is_taxed(self):
        fake = self.seattle([{"id": "il_1", "amount": 500, "description": "Bread",
                              "metadata": {"tax_category": "food_and_food_ingredients"}}])
        engine = TaxEngine(FIXTURES)
        add_tax_to_invoice(fake, engine, "in_1")
        self.assertIn("Bread", fake.invoice["metadata"]["tax_engine_note"])
        fake.lines[0]["metadata"] = {"tax_category": "clothing"}
        add_tax_to_invoice(fake, engine, "in_1")
        self.assertEqual(fake.invoice["metadata"]["tax_engine_note"], "")      # "" deletes it in Stripe


class RealStripeObjectTest(unittest.TestCase):
    """Runs the adapter on real stripe.StripeObject values when the stripe package is installed."""

    def test_adapter_reads_real_stripe_objects(self):
        try:
            import stripe
        except ImportError:
            self.skipTest("stripe package not installed")
        wrap = lambda d: stripe.StripeObject.construct_from(d, "sk_test_x")
        fake = FakeStripe(chicago_invoice(), [{"id": "il_1", "amount": 5000, "discount_amounts": []}])
        fake.retrieve = lambda invoice_id: wrap(chicago_invoice())
        fake.list = lambda invoice_id, params: FakePage([wrap(fake.lines[0])])
        self.assertEqual(add_tax_to_invoice(fake, TaxEngine(FIXTURES), "in_1"), 525)


if __name__ == "__main__":
    unittest.main()
