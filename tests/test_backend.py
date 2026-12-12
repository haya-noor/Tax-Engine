"""Multi-business backend tests: account stores, the event router, webhook signatures."""

import hashlib
import hmac
import json
import time
import unittest
from pathlib import Path

import stripe

from adapters.stripe_invoice_tax import _WRITTEN
from backend.account_store import Account, MemoryStore, SupabaseStore
from backend.event_router import EventRouter
from stripe_tax_webhook import verify
from taxengine import TaxEngine
from taxengine.states import STATES, ready_states
from tests.test_stripe_invoice_tax import FakeStripe

FIXTURES = Path(__file__).parent / "fixtures" / "rates"


def seattle_invoice():
    return {"id": "in_1", "status": "draft", "customer_shipping": None,
            "customer_address": {"postal_code": "98101", "state": "WA", "country": "US"}}


class MemoryStoreTest(unittest.TestCase):
    def test_install_uninstall_and_reinstall_keep_settings(self):
        store = MemoryStore()
        store.installed("acct_1", install_id="appinst_1")
        self.assertEqual(store.get("acct_1").collect_in, ("WA",))
        store.get("acct_1").collect_in = ("WA", "OR")
        store.uninstalled("acct_1")
        self.assertFalse(store.get("acct_1").active)
        account = store.installed("acct_1")
        self.assertTrue(account.active)
        self.assertEqual(account.collect_in, ("WA", "OR"))
        self.assertEqual(account.install_id, "appinst_1")


class RouterTest(unittest.TestCase):
    def setUp(self):
        _WRITTEN.clear()        # handle_event remembers what it wrote, across tests too
        self.store = MemoryStore()
        self.clients = {}       # account (None = own) -> FakeStripe

        self.keys = {}          # account (None = own) -> API key used

        def factory(key, account=None):
            self.assertTrue(key.startswith(("sk_test_", "sk_live_")))
            self.keys[account] = key
            return self.clients.setdefault(account, FakeStripe(seattle_invoice(), [{"id": "il_1", "amount": 10000}]))

        self.router = EventRouter("sk_test_x", TaxEngine(FIXTURES), self.store, client_factory=factory)
        self.router._engines[("WA",)] = TaxEngine(FIXTURES, collect_in={"WA"})

    def invoice_event(self, account=None, livemode=False):
        event = {"type": "invoice.created", "livemode": livemode,
                 "data": {"object": {"id": "in_1", "status": "draft"}}}
        if account:
            event["account"] = account
        return event

    def install(self, account="acct_1", kind="apps.install.created"):
        return self.router.handle({"type": kind, "account": account, "livemode": False,
                                   "data": {"object": {"id": "appinst_1", "object": "apps.install"}}})

    def test_install_then_invoice_is_taxed_for_that_account(self):
        self.assertIn("installed", self.install())
        self.assertEqual(self.store.get("acct_1").install_id, "appinst_1")
        note = self.router.handle(self.invoice_event("acct_1"))
        self.assertTrue(note.startswith("acct_1: in_1: tax"), note)
        self.assertIn("il_1", self.clients["acct_1"].updates)       # written as acct_1, not the platform

    def test_events_from_accounts_without_the_app_are_ignored(self):
        self.assertIn("not installed", self.router.handle(self.invoice_event("acct_2")))
        self.install()
        self.install(kind="apps.install.deleted")
        self.assertIn("not installed", self.router.handle(self.invoice_event("acct_1")))
        self.assertNotIn("acct_1", self.clients)

    def test_older_install_event_names(self):
        self.install(kind="app.install.created")
        self.assertTrue(self.store.get("acct_1").active)
        self.router.handle({"type": "account.application.deauthorized", "account": "acct_1",
                            "data": {"object": {"id": "ca_1", "object": "application"}}})
        self.assertFalse(self.store.get("acct_1").active)

    def test_live_mode_is_off_without_a_live_key(self):
        self.install()
        self.assertIn("live mode is not enabled", self.router.handle(self.invoice_event("acct_1", livemode=True)))
        self.assertIn("live mode is not enabled", self.router.handle(self.invoice_event(livemode=True)))
        self.assertEqual(self.clients, {})

    def test_with_a_live_key_live_events_use_it_and_test_events_do_not(self):
        self.router.live_api_key = "sk_live_x"
        self.install()
        note = self.router.handle(self.invoice_event("acct_1", livemode=True))
        self.assertTrue(note.startswith("acct_1: in_1: tax"), note)
        self.assertEqual(self.keys["acct_1"], "sk_live_x")
        self.router.handle(self.invoice_event(livemode=False))
        self.assertEqual(self.keys[None], "sk_test_x")

    def test_own_account_events_work_as_before(self):
        note = self.router.handle(self.invoice_event())
        self.assertTrue(note.startswith("in_1: tax"), note)
        self.assertIn("il_1", self.clients[None].updates)

    def test_without_a_database_connected_accounts_are_refused(self):
        self.router.store = None
        self.assertIn("no database", self.router.handle(self.invoice_event("acct_1")))
        self.assertIn("no database", self.install())


class FromEnvTest(unittest.TestCase):
    """Server settings: test mode always, live mode only with a live key and live secrets."""

    BASE = {"STRIPE_SECRET_KEY": "sk_test_a", "STRIPE_WEBHOOK_SECRET": "whsec_t",
            "STRIPE_CONNECT_WEBHOOK_SECRET": "whsec_tc", "TAXENGINE_DOR_LOOKUP": "0"}

    def load(self, **extra):
        from unittest import mock
        import stripe_tax_webhook
        with mock.patch.dict("os.environ", {**self.BASE, **extra}, clear=True):
            return stripe_tax_webhook.from_env()

    def test_test_mode_only_by_default(self):
        router, secrets, _ = self.load()
        self.assertFalse(router.live_enabled)
        self.assertEqual(secrets, ["whsec_t", "whsec_tc"])

    def test_live_key_turns_live_mode_on_with_its_secrets(self):
        router, secrets, _ = self.load(STRIPE_LIVE_SECRET_KEY="rk_live_b", STRIPE_LIVE_CONNECT_WEBHOOK_SECRET="whsec_lc")
        self.assertTrue(router.live_enabled)
        self.assertEqual(secrets, ["whsec_t", "whsec_tc", "whsec_lc"])

    def test_wrong_or_incomplete_keys_are_refused(self):
        with self.assertRaises(ValueError):
            self.load(STRIPE_SECRET_KEY="sk_live_swapped")
        with self.assertRaises(ValueError):
            self.load(STRIPE_LIVE_SECRET_KEY="sk_test_swapped", STRIPE_LIVE_CONNECT_WEBHOOK_SECRET="whsec_lc")
        with self.assertRaises(ValueError):
            self.load(STRIPE_LIVE_SECRET_KEY="sk_live_b")       # no live signing secret

    def test_live_secrets_are_ignored_while_live_mode_is_off(self):
        _, secrets, _ = self.load(STRIPE_LIVE_CONNECT_WEBHOOK_SECRET="whsec_lc")
        self.assertNotIn("whsec_lc", secrets)


class SupabaseStoreTest(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.reply = None

        def send(method, url, headers, body):
            self.sent.append((method, url, headers, json.loads(body) if body else None))
            return self.reply

        self.store = SupabaseStore("https://abc.supabase.co/", "service-key", send=send)

    def test_get_reads_one_row(self):
        self.reply = [{"account_id": "acct_1", "status": "active", "livemode": False,
                       "install_id": None, "collect_in": ["WA"]}]
        self.assertEqual(self.store.get("acct_1"), Account("acct_1"))
        method, url, headers, _ = self.sent[0]
        self.assertEqual(method, "GET")
        self.assertEqual(url, "https://abc.supabase.co/rest/v1/accounts?account_id=eq.acct_1&select=%2A")
        self.assertEqual(headers["apikey"], "service-key")
        self.assertNotIn("Authorization", headers)      # new sb_secret_ keys are not JWTs
        self.reply = []
        self.assertIsNone(self.store.get("acct_2"))

    def test_rest_endpoint_url_is_accepted_too(self):
        for url in ("https://abc.supabase.co/rest/v1", "https://abc.supabase.co/rest/v1/ "):
            self.assertEqual(SupabaseStore(url, "k").base, "https://abc.supabase.co/rest/v1/accounts")

    def test_legacy_service_role_jwt_also_goes_in_authorization(self):
        store = SupabaseStore("https://abc.supabase.co", "eyJhbGciOi.legacy", send=lambda *a: [])
        self.assertEqual(store.headers["Authorization"], "Bearer eyJhbGciOi.legacy")

    def test_install_is_an_upsert_that_keeps_settings(self):
        self.reply = [{"account_id": "acct_1", "status": "active", "collect_in": ["WA"]}]
        self.store.installed("acct_1", install_id="appinst_1")
        method, url, headers, body = self.sent[0]
        self.assertEqual(method, "POST")
        self.assertIn("on_conflict=account_id", url)
        self.assertIn("merge-duplicates", headers["Prefer"])
        self.assertEqual(body, [{"account_id": "acct_1", "status": "active", "livemode": False,
                                 "install_id": "appinst_1"}])
        self.assertNotIn("collect_in", body[0])     # a reinstall must not reset the settings

    def test_uninstall_marks_the_row(self):
        self.reply = [{"account_id": "acct_1", "status": "uninstalled"}]
        self.assertFalse(self.store.uninstalled("acct_1").active)
        method, url, _, body = self.sent[0]
        self.assertEqual((method, body), ("PATCH", {"status": "uninstalled"}))


class SignatureTest(unittest.TestCase):
    def sign(self, payload, secret):
        t = int(time.time())
        mac = hmac.new(secret.encode(), f"{t}.{payload}".encode(), hashlib.sha256).hexdigest()
        return f"t={t},v1={mac}"

    def test_accepts_either_endpoint_secret(self):
        payload = json.dumps({"id": "evt_1", "object": "event", "type": "invoice.created", "data": {"object": {}}})
        secrets = ["whsec_own", "whsec_connect"]
        self.assertEqual(verify(payload, self.sign(payload, "whsec_connect"), secrets).id, "evt_1")
        with self.assertRaises(stripe.SignatureVerificationError):
            verify(payload, self.sign(payload, "whsec_other"), secrets)


if __name__ == "__main__":
    unittest.main()


class SettingsApiTest(unittest.TestCase):
    """The settings screen's requests, signed the way fetchStripeSignature() signs them."""

    SECRET = "absec_test"

    def setUp(self):
        self.store = MemoryStore()
        self.store.installed("acct_1")

    def call(self, path, body, signed_fields=(), secret=SECRET, client_for=None):
        from backend.settings_api import handle_settings, signed_payload
        payload = signed_payload(signed_fields, body)
        t = int(time.time())
        mac = hmac.new(secret.encode(), f"{t}.{payload}".encode(), hashlib.sha256).hexdigest()
        return handle_settings(path, json.dumps(body).encode(), f"t={t},v1={mac}", self.store, self.SECRET, client_for)

    def test_recent_problems_are_listed(self):
        invoices = [
            {"id": "in_3", "number": "", "status": "draft", "customer_name": "Krammer", "created": 3,
             "metadata": {"tax_engine_problem": "No tax added: no address"}},
            {"id": "in_2", "status": "paid", "created": 2, "metadata": {"tax_engine_state": "WA"}},
            {"id": "in_1", "status": "void", "created": 1, "metadata": {"tax_engine_problem": "old"}},
        ]
        seen = []

        class Client:
            class v1:
                class invoices:
                    @staticmethod
                    def list(params):
                        return type("Page", (), {"data": invoices})()

        def client_for(account, livemode):
            seen.append((account, livemode))
            return Client

        body = {"livemode": False, "user_id": "usr_1", "account_id": "acct_1"}
        status, data = self.call("/settings/get", body, ("livemode",), client_for=client_for)
        self.assertEqual(status, 200)
        self.assertEqual([(p["invoice"], p["customer"], p["problem"]) for p in data["problems"]],
                         [("in_3", "Krammer", "No tax added: no address")])
        self.assertEqual(seen, [("acct_1", False)])
        # livemode must be signed when it is sent
        self.assertEqual(self.call("/settings/get", body, client_for=client_for)[0], 401)

    def test_get_and_save(self):
        ids = {"user_id": "usr_1", "account_id": "acct_1"}
        status, data = self.call("/settings/get", ids)
        self.assertEqual((status, data["collect_in"], data["supported_states"]), (200, ["WA"], ready_states()))
        self.assertEqual(data["state_names"], {code: STATES[code].NAME for code in ready_states()})
        self.assertEqual((data["plan"]["status"], data["plan"]["days_left"]), ("trial", 90))
        status, data = self.call("/settings/save", {"collect_in": [], **ids}, ("collect_in",))
        self.assertEqual((status, data["collect_in"]), (200, []))
        self.assertEqual(self.store.get("acct_1").collect_in, ())

    def test_signed_payload_matches_javascript(self):
        from backend.settings_api import signed_payload
        body = {"collect_in": ["WA"], "user_id": "usr_1", "account_id": "acct_1"}
        # JSON.stringify({collect_in: ['WA'], user_id: 'usr_1', account_id: 'acct_1'})
        self.assertEqual(signed_payload(("collect_in",), body),
                         '{"collect_in":["WA"],"user_id":"usr_1","account_id":"acct_1"}')

    def test_bad_signature_or_other_account_is_refused(self):
        ids = {"user_id": "usr_1", "account_id": "acct_1"}
        self.assertEqual(self.call("/settings/get", ids, secret="absec_wrong")[0], 401)
        # Changing the body after signing breaks the signature.
        from backend.settings_api import handle_settings, signed_payload
        t = int(time.time())
        mac = hmac.new(self.SECRET.encode(), f"{t}.{signed_payload((), ids)}".encode(), hashlib.sha256).hexdigest()
        forged = json.dumps({"user_id": "usr_1", "account_id": "acct_2"}).encode()
        self.assertEqual(handle_settings("/settings/get", forged, f"t={t},v1={mac}", self.store, self.SECRET)[0], 401)
        self.assertEqual(self.call("/settings/get", {"user_id": "u", "account_id": "acct_9"})[0], 404)

    def test_only_supported_states_can_be_saved(self):
        body = {"collect_in": ["CA"], "user_id": "usr_1", "account_id": "acct_1"}
        self.assertEqual(self.call("/settings/save", body, ("collect_in",))[0], 400)

    def test_account_collecting_nowhere_gets_no_tax(self):
        self.store.set_collect_in("acct_1", [])
        router = EventRouter("sk_test_x", TaxEngine(FIXTURES), self.store,
                             client_factory=lambda key, account=None: account and self.fail("no Stripe call expected"))
        event = {"type": "invoice.created", "account": "acct_1", "data": {"object": {"id": "in_1", "status": "draft"}}}
        self.assertIn("not collecting", router.handle(event))


class SettingsHttpTest(unittest.TestCase):
    """Errors reach the settings screen as JSON with CORS headers, never as a bare "Failed to fetch"."""

    def serve(self, handler_class):
        import threading
        from http.server import HTTPServer
        server = HTTPServer(("127.0.0.1", 0), handler_class)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def post(self, url):
        import urllib.error
        import urllib.request
        req = urllib.request.Request(url, data=b'{"user_id":"u","account_id":"a"}', method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.headers, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, e.headers, json.loads(e.read())

    def test_a_crash_in_the_settings_api_is_reported(self):
        from unittest import mock
        from stripe_tax_webhook import make_handler
        router = EventRouter("sk_test_x", TaxEngine(FIXTURES), MemoryStore(), client_factory=lambda *a, **k: None)
        base = self.serve(make_handler(router, "whsec_x", "absec_x"))
        with mock.patch("stripe_tax_webhook.handle_settings", side_effect=ConnectionError("db down")):
            status, headers, data = self.post(base + "/settings/get")
        self.assertEqual(status, 500)
        self.assertEqual(headers["Access-Control-Allow-Origin"], "*")
        self.assertIn("ConnectionError", data["error"])

    def test_missing_server_settings_are_reported(self):
        import importlib
        import os
        from unittest import mock
        with mock.patch.dict(os.environ, {"STRIPE_SECRET_KEY": "", "STRIPE_WEBHOOK_SECRET": ""}):
            import api.vercel_handler as vh
            vh = importlib.reload(vh)
        base = self.serve(vh.handler)
        status, headers, data = self.post(base + "/settings/get")
        self.assertEqual(status, 500)
        self.assertEqual(headers["Access-Control-Allow-Origin"], "*")
        self.assertIn("not configured", data["error"])
