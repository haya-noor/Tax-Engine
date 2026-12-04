"""The app's settings screen in the Stripe Dashboard talks to these two endpoints.

    POST /settings/get    {livemode} -> {"collect_in": ["WA"], "supported_states": ["WA"],
                                         "state_names": {"WA": "Washington"}, "plan": {...},
                                         "problems": [...]}
    POST /settings/save   {"collect_in": ["WA"]} -> the saved settings

problems lists the business's recent invoices that Tax Engine couldn't tax, with
the reason (the tax_engine_problem metadata, see adapters/stripe_invoice_tax.py),
so the business can fix them. state_names gives each supported state's name, so the
screen needs no change when a state is added. livemode is optional (older app versions don't
send it) and says which mode's invoices to read. plan is the free trial's state
(backend/trial.py plan_status): days left, or that it has ended.

The screen (stripe-app/src/views/AppSettings.tsx) signs each request with
fetchStripeSignature(); Stripe signs the JSON {...payload, user_id, account_id}
with the app's signing secret (absec_..., STRIPE_APP_SECRET). We rebuild that
exact JSON from the body and check the signature, so only the Stripe account
that the Dashboard user is signed in to can read or change its own settings.

Docs: https://docs.stripe.com/stripe-apps/build-backend
"""

import json

import stripe

from adapters.stripe_invoice_tax import PROBLEM_KEY, plain
from backend.trial import plan_status
from taxengine import state_names, taxability_files

SETTINGS_PATHS = ("/settings/get", "/settings/save")


def supported_states():
    """States the engine has product rules for (taxengine/states/)."""
    return sorted(taxability_files())


def signed_payload(fields, body):
    """The JSON string the Dashboard signed: the extra fields in order, then user_id and account_id."""
    data = {k: body[k] for k in fields}
    data["user_id"] = body["user_id"]
    data["account_id"] = body["account_id"]
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False)


RECENT_INVOICES = 100      # how many of the latest invoices to check for problems


def recent_problems(client):
    """The latest invoices that carry a tax problem note, newest first."""
    out = []
    for inv in client.v1.invoices.list({"limit": RECENT_INVOICES}).data:
        inv = plain(inv)
        problem = (inv.get("metadata") or {}).get(PROBLEM_KEY)
        if problem and inv.get("status") != "void":
            out.append({"invoice": inv["id"], "number": inv.get("number") or "", "status": inv.get("status"),
                        "customer": inv.get("customer_name") or inv.get("customer_email") or "",
                        "created": inv.get("created"), "problem": problem})
    return out


def handle_settings(path, raw_body, signature, store, app_secret, client_for=None, trial_cutoff=False):
    """(HTTP status, JSON-able reply) for a settings request.

    client_for(account_id, livemode) gives a Stripe client acting for the account
    (or None when that mode is off); without it, no problems are listed. trial_cutoff
    says whether a business whose trial ended still gets tax (see backend/trial.py).
    """
    if store is None or not app_secret:
        return 503, {"error": "settings are not configured on the server"}
    try:
        body = json.loads(raw_body or b"{}")
        fields = ("collect_in",) if path == "/settings/save" else ()
        if path == "/settings/get" and "livemode" in body:
            fields = ("livemode",)
        stripe.WebhookSignature.verify_header(signed_payload(fields, body), signature or "", app_secret)
    except (ValueError, KeyError, TypeError, stripe.SignatureVerificationError):
        return 401, {"error": "invalid signature"}

    account_id = body["account_id"]
    account = store.get(account_id)
    if not account or not account.active:
        return 404, {"error": "the app is not installed on this account"}
    if path == "/settings/save":
        states = body["collect_in"]
        if not isinstance(states, list) or any(s not in supported_states() for s in states):
            return 400, {"error": f"collect_in must be a list of: {', '.join(supported_states())}"}
        account = store.set_collect_in(account_id, sorted(set(states)))
    names = state_names()
    reply = {"collect_in": list(account.collect_in), "supported_states": supported_states(),
             "state_names": {s: names.get(s, s) for s in supported_states()},
             "plan": plan_status(account, trial_cutoff)}
    if path == "/settings/get" and client_for:
        client = client_for(account_id, bool(body.get("livemode")))
        try:
            reply["problems"] = recent_problems(client) if client else []
        except stripe.StripeError as e:     # the settings still load; say why the list is missing
            reply["problems_error"] = e.user_message or str(e)
    return 200, reply
