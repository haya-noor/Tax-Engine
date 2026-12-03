"""Partial refunds with tax, for the "Refund with tax" panel on an invoice in the Dashboard.

Stripe's own credit note screen can credit a whole line (and gives our tax back
with it) or add a custom amount (with no tax). It can't credit part of a line
together with its share of our tax. These two endpoints do that:

    POST /refund/lines   {invoice_id, livemode}
        -> {"status": "paid", "currency": "usd", "lines": [{id, description, amount, tax, taxes: [...]}]}
    POST /refund/create  {invoice_id, line_id, amount, reason, settle, livemode}
        -> {"credit_note": "cn_...", "amount": 5000, "tax": 528, "total": 5528}

amount is in cents, before tax. The tax credited is the line's tax in the same
share: $50 of a $200 line gives back 50/200 of each tax (state and local). On a
paid invoice, settle says where the money goes: "refund" (back to the card),
"credit" (the customer's credit balance) or "outside" (refunded outside Stripe).

The panel signs each request like the settings screen (see settings_api.py), so
only the Stripe account the Dashboard user is signed in to can act on its own
invoices.
"""

import json
from decimal import ROUND_HALF_UP, Decimal

import stripe

from adapters.stripe_invoice_tax import plain
from .settings_api import signed_payload

REFUND_PATHS = ("/refund/lines", "/refund/create")
REASONS = ("duplicate", "fraudulent", "order_change", "product_unsatisfactory")
SETTLE = {"refund": "refund_amount", "credit": "credit_amount", "outside": "out_of_band_amount"}
SIGNED_FIELDS = {
    "/refund/lines": ("invoice_id", "livemode"),
    "/refund/create": ("invoice_id", "line_id", "amount", "reason", "settle", "livemode"),
}


class RefundError(ValueError):
    """A refund the request can't make; the message is shown in the panel."""


def line_taxes(line):
    """[(amount, taxable_amount, tax_rate_id)] of the tax on an invoice line, in either API shape."""
    out = []
    for t in line.get("taxes") or []:          # API 2025-03-31 and later
        rate = (t.get("tax_rate_details") or {}).get("tax_rate")
        out.append((t.get("amount", 0), t.get("taxable_amount") or 0, rate if isinstance(rate, str) else (rate or {}).get("id")))
    for t in line.get("tax_amounts") or []:    # older API versions
        rate = t.get("tax_rate")
        out.append((t.get("amount", 0), t.get("taxable_amount") or 0, rate if isinstance(rate, str) else (rate or {}).get("id")))
    return out


def share(cents, part, whole):
    """cents x part / whole, rounded half up to a whole cent."""
    return int((Decimal(cents) * part / whole).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def tax_for_credit(line, amount):
    """The tax_amounts for crediting `amount` cents (before tax) of an invoice line."""
    out = []
    for tax, taxable, rate in line_taxes(line):
        if not rate:
            raise RefundError("this line's tax has no tax rate id; credit it from Stripe's credit note screen")
        out.append({"amount": share(tax, amount, taxable) if taxable else 0,
                    "taxable_amount": amount, "tax_rate": rate})
    return out


def invoice_lines(client, invoice_id):
    return [plain(line) for line in
            client.v1.invoices.line_items.list(invoice_id, {"limit": 100}).auto_paging_iter()]


def lines_reply(client, invoice_id):
    invoice = plain(client.v1.invoices.retrieve(invoice_id))
    lines = []
    for line in invoice_lines(client, invoice_id):
        taxes = line_taxes(line)
        lines.append({"id": line["id"], "description": line.get("description") or "",
                      "amount": line.get("amount", 0), "tax": sum(t[0] for t in taxes),
                      "taxes": [{"amount": a, "taxable_amount": b} for a, b, _ in taxes]})
    return {"status": invoice.get("status"), "currency": invoice.get("currency"), "lines": lines}


def create_credit_note(client, invoice_id, line_id, amount, reason, settle):
    """Credit `amount` cents of one line with its share of tax. Returns the reply for the panel."""
    if not isinstance(amount, int) or amount <= 0:
        raise RefundError("enter an amount above zero")
    if reason not in REASONS:
        raise RefundError(f"reason must be one of: {', '.join(REASONS)}")
    invoice = plain(client.v1.invoices.retrieve(invoice_id))
    if invoice.get("status") not in ("open", "paid"):
        raise RefundError(f"only open or paid invoices can be refunded (this one is {invoice.get('status')})")
    line = next((l for l in invoice_lines(client, invoice_id) if l["id"] == line_id), None)
    if line is None:
        raise RefundError("that line is not on this invoice")
    if amount > line.get("amount", 0):
        raise RefundError("the amount is more than the line's amount")
    tax_amounts = tax_for_credit(line, amount)
    tax = sum(t["amount"] for t in tax_amounts)
    params = {
        "invoice": invoice_id,
        "reason": reason,
        "lines": [{"type": "invoice_line_item", "invoice_line_item": line_id, "amount": amount,
                   "tax_amounts": tax_amounts}],
    }
    if invoice.get("status") == "paid":
        if settle not in SETTLE:
            raise RefundError("choose where the money goes: refund, credit or outside")
        params[SETTLE[settle]] = amount + tax
    note = plain(client.v1.credit_notes.create(params))
    return {"credit_note": note.get("id"), "amount": amount, "tax": tax, "total": amount + tax}


def handle_refund(path, raw_body, signature, store, app_secret, client_for):
    """(HTTP status, JSON-able reply). client_for(account_id, livemode) gives a Stripe client or None."""
    if store is None or not app_secret:
        return 503, {"error": "refunds are not configured on the server"}
    try:
        body = json.loads(raw_body or b"{}")
        stripe.WebhookSignature.verify_header(signed_payload(SIGNED_FIELDS[path], body), signature or "", app_secret)
    except (ValueError, KeyError, TypeError, stripe.SignatureVerificationError):
        return 401, {"error": "invalid signature"}
    account_id = body["account_id"]
    account = store.get(account_id)
    if not account or not account.active:
        return 404, {"error": "the app is not installed on this account"}
    client = client_for(account_id, bool(body["livemode"]))
    if client is None:
        return 400, {"error": "live mode is not enabled on the server yet"}
    try:
        if path == "/refund/lines":
            return 200, lines_reply(client, body["invoice_id"])
        return 200, create_credit_note(client, body["invoice_id"], body["line_id"], body["amount"],
                                       body["reason"], body["settle"])
    except RefundError as e:
        return 400, {"error": str(e)}
    except stripe.StripeError as e:
        return 400, {"error": e.user_message or str(e)}
