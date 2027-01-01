"""Add tax automatically to every new Stripe invoice, the way Numeral does.

Stripe sends an "invoice.created" event when it makes a draft invoice (for
example each subscription renewal). Subscription invoices stay drafts for about
an hour, and this server adds our tax in that window, before Stripe finalizes.

Try it locally with the Stripe CLI (test mode):

    $env:STRIPE_SECRET_KEY = "sk_test_..."
    stripe listen --api-key $env:STRIPE_SECRET_KEY --events invoice.created,invoice.updated,invoiceitem.created,invoiceitem.deleted,customer.updated --forward-to localhost:4242/webhook
    (it prints a whsec_... secret)
    $env:STRIPE_WEBHOOK_SECRET = "whsec_..."
    python stripe_tax_webhook.py

It also listens for "invoice.updated", "invoiceitem.created" and
"invoiceitem.deleted", so an invoice you build by hand in the Dashboard gets its
tax recalculated each time you add, change or remove an item. (Stripe has no
"invoiceitem.updated" event; a changed price arrives as "invoice.updated".) By the time you
press Send, the tax is on it. (Give it a second or two after the last item.)
It also listens for "customer.updated": when a customer's address changes, their
draft invoices are re-taxed, since Stripe sends no invoice event for that.

Businesses that install the app from the Stripe Marketplace send their events to
the same /webhook, through a Connect endpoint; backend/event_router.py taxes each
one's invoices with its own settings, kept in Supabase (see docs/supabase.md).

To run it for real, without your computer, host it: on Vercel through
api/vercel_handler.py (see docs/hosting.md), or anywhere that runs Python with
HOST=0.0.0.0 and PORT set. Then add its https://.../webhook URL in the Stripe
Dashboard under Developers > Webhooks, with the events in EVENTS (adapters/stripe_invoice_tax.py).
"""

import json
import logging
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

import stripe

from adapters.stripe_invoice_tax import EVENTS
from backend.account_store import SupabaseStore
from backend.event_router import INSTALL_EVENTS, UNINSTALL_EVENTS, EventRouter
from backend.settings_api import SETTINGS_PATHS, handle_settings
from taxengine import TaxEngine, address_resolvers, parse_states

PORT = int(os.environ.get("PORT", "4242"))
HOST = os.environ.get("HOST", "localhost")    # 0.0.0.0 when hosted
WEBHOOK_PATHS = ("/webhook",)


def verify(payload, signature, secrets):
    """The event, if it is signed with one of the secrets (each Stripe endpoint has its own)."""
    for secret in secrets:
        try:
            return stripe.Webhook.construct_event(payload, signature, secret)
        except stripe.SignatureVerificationError:
            continue
    raise stripe.SignatureVerificationError("no matching signing secret", signature)


class BaseHandler(BaseHTTPRequestHandler):
    """Replies with CORS headers, so the app's settings screen (another origin) can read them.
    Every settings request is authenticated by its Stripe signature, so any origin is fine."""

    def do_OPTIONS(self):
        # CORS preflight from the settings screen in the Stripe Dashboard.
        self.send_response(204)
        self.cors_headers()
        self.end_headers()

    def cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Stripe-Signature")

    def reply(self, code, text, content_type="text/plain"):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.cors_headers()
        self.end_headers()
        self.wfile.write(text.encode())


def make_handler(router, webhook_secrets, app_secret=None):
    """The HTTP handler: Stripe webhooks on /webhook, the app's settings screen on /settings/*.

    app_secret is the Stripe App's signing secret (absec_...), for the settings screen.
    """
    if isinstance(webhook_secrets, str):
        webhook_secrets = [webhook_secrets]

    class Handler(BaseHandler):
        def do_GET(self):
            # Health check for the hosting service: "is the server up?"
            self.reply(200, "tax engine webhook: ok" + (" (live mode on)" if router.live_enabled else ""))

        def do_POST(self):
            path = self.path.split("?")[0]
            payload = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if path in SETTINGS_PATHS:
                try:
                    status, data = handle_settings(path, payload, self.headers.get("Stripe-Signature"),
                                                   router.store, app_secret, router.client_for,
                                                   router.trial_cutoff)
                except Exception as e:  # e.g. the database is unreachable: tell the settings screen
                    print(f"{path}: failed: {e!r}", flush=True)
                    status, data = 500, {"error": f"server error ({type(e).__name__}), see the server logs"}
                return self.reply(status, json.dumps(data), "application/json")
            if path not in WEBHOOK_PATHS:
                return self.reply(404, "not found")
            try:
                event = verify(payload, self.headers.get("Stripe-Signature"), webhook_secrets)
            except (ValueError, stripe.SignatureVerificationError):
                return self.reply(400, "bad signature")

            try:
                note = router.handle(event.to_dict())
            except Exception as e:     # e.g. a Stripe API error: show it instead of dropping the request
                note = f"{event.type}: failed: {e}"
            if note:
                print(note, flush=True)
            self.reply(200, "ok")

    return Handler


TEST_KEYS = ("sk_test_", "rk_test_")
LIVE_KEYS = ("sk_live_", "rk_live_")


def env(name):
    return os.environ.get(name, "").strip()


def from_env():
    """(router, webhook_secrets, app_secret) from environment variables; ValueError if one is wrong.

    STRIPE_SECRET_KEY is the test mode key and STRIPE_WEBHOOK_SECRET the signing secret
    of the platform's own endpoint. STRIPE_CONNECT_WEBHOOK_SECRET is the signing secret
    of the Connect endpoint that receives events from businesses that installed the app;
    STRIPE_APP_SECRET (absec_...) checks requests from the app's settings screen.
    SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are optional: without them only the
    platform's own account is served, not businesses that installed the app.

    Live mode is off unless STRIPE_LIVE_SECRET_KEY is set (sk_live_ or rk_live_). Live
    endpoints have their own signing secrets: STRIPE_LIVE_WEBHOOK_SECRET and
    STRIPE_LIVE_CONNECT_WEBHOOK_SECRET.

    TAXENGINE_TRIAL_CUTOFF=1 stops taxing for businesses whose free trial has ended
    (backend/trial.py). It is off by default: until payments exist, nobody is cut off.
    """
    key, secret = env("STRIPE_SECRET_KEY"), env("STRIPE_WEBHOOK_SECRET")
    if not key.startswith(TEST_KEYS) or not secret:
        raise ValueError("Set STRIPE_SECRET_KEY (a test key, sk_test_...) and STRIPE_WEBHOOK_SECRET (whsec_...).")
    live_key = env("STRIPE_LIVE_SECRET_KEY") or None
    if live_key and not live_key.startswith(LIVE_KEYS):
        raise ValueError("STRIPE_LIVE_SECRET_KEY must be a live key (sk_live_... or rk_live_...).")
    live_secrets = [s for s in (env("STRIPE_LIVE_WEBHOOK_SECRET"), env("STRIPE_LIVE_CONNECT_WEBHOOK_SECRET")) if s]
    if live_key and not live_secrets:
        raise ValueError("Live mode needs the live endpoints' signing secrets: STRIPE_LIVE_CONNECT_WEBHOOK_SECRET"
                         " (and STRIPE_LIVE_WEBHOOK_SECRET for the platform's own live endpoint).")
    # Rates by street address where a state has its own source (Washington: DOR; Alaska: the commission lookup).
    # TAXENGINE_DOR_LOOKUP=0 turns the web lookups off and uses the files and ZIP tables only.
    resolvers = address_resolvers(use_web_lookup=env("TAXENGINE_DOR_LOOKUP") != "0")
    engine = TaxEngine(collect_in=parse_states(env("TAXENGINE_COLLECT_IN")), resolvers=resolvers)
    supabase_url, supabase_key = env("SUPABASE_URL"), env("SUPABASE_SERVICE_ROLE_KEY")
    store = SupabaseStore(supabase_url, supabase_key) if supabase_url and supabase_key else None
    secrets = [secret] + [s for s in [env("STRIPE_CONNECT_WEBHOOK_SECRET")] if s]
    if live_key:
        secrets += live_secrets
    app_secret = env("STRIPE_APP_SECRET") or None
    cutoff = env("TAXENGINE_TRIAL_CUTOFF") == "1"
    return (EventRouter(key, engine, store, resolvers, live_api_key=live_key, trial_cutoff=cutoff),
            secrets, app_secret)


def main():
    logging.basicConfig(format="note: %(message)s")
    try:
        router, secrets, app_secret = from_env()
    except ValueError as e:
        sys.exit(str(e))
    server = HTTPServer((HOST, PORT), make_handler(router, secrets, app_secret))
    events = EVENTS + INSTALL_EVENTS + UNINSTALL_EVENTS
    print(f"Listening on http://{HOST}:{PORT}/webhook for: {', '.join(events)}")
    if router.store is None:
        print("No SUPABASE_URL: serving this Stripe account only, not app installs.")
    print("Live mode: " + ("ON" if router.live_enabled else "off (test mode only)"))
    server.serve_forever()


if __name__ == "__main__":
    main()
