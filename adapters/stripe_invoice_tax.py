"""Stripe adapter: add the engine's sales tax to a draft Stripe invoice.

For each line on the invoice, the engine works out the tax from the customer's
address and the line's product category, and writes it to the line as Stripe
"manual tax amounts", one per layer (state, county, city, special district).
The invoice must still be a draft: Stripe doesn't allow tax changes after it
is finalized.

A new draft with "Collect tax automatically" (Stripe Tax) on has it switched off,
so this engine taxes it. When tax can't be added (no address, a ZIP code the state
doesn't know, Stripe Tax switched back on later), the reason is written on the invoice as the metadata key
tax_engine_problem, so the business sees it on the invoice and on the app's
settings page. It is removed once the tax is added.

When a line gets no tax (an exempt product, or a state the business doesn't
collect in), tax_engine_note says which line and why, e.g. "Not taxed: battery
(software as a service business) is exempt in North Carolina". Metadata is not
shown to the customer.

Stripe's guide: https://docs.stripe.com/invoicing/taxes/manual-tax-amounts
"""

import re
from decimal import Decimal

from taxengine import Address, CartLine, UnknownZipError, calculate_cart, money
from taxengine.shared.product_taxability import SHIPPING, canonical_category

from .stripe_tax_codes import category_for_tax_code

CATEGORY_KEY = "tax_category"
RECORD_PREFIX = "tax_engine_"    # invoice metadata keys written by record_for(); read by the monthly report
PROBLEM_KEY = RECORD_PREFIX + "problem"     # why tax could not be added; not part of the record
NOTE_KEY = RECORD_PREFIX + "note"           # which lines got no tax and why; not part of the record
NOTE_LIMIT = 500                            # Stripe's limit on a metadata value
AUTOMATIC_TAX_PROBLEM = ("No tax added: 'Collect tax automatically' (Stripe Tax) is on for this invoice. "
                         "Turn it off so Tax Engine can add the tax.")
STRIPE_LEVEL = {"state": "state", "county": "county", "city": "city", "special": "district", "local": "multiple"}
LAYER_NAME = {"state": "State", "county": "County", "city": "City", "special": "Special district", "local": "Local"}


class NoTaxAddressError(ValueError):
    """The invoice has no US address with a ZIP code and state to tax."""


def plain(obj):
    """Stripe's objects aren't dicts (no .get); work on a plain dict copy."""
    return obj.to_dict() if hasattr(obj, "to_dict") else obj


def to_cents(dollars):
    return int(money(dollars) * 100)


def to_dollars(cents):
    return Decimal(cents) / 100


def invoice_street_address(invoice):
    """The address to tax, as an Address: the shipping address if there is one, else the billing address."""
    shipping = invoice.get("customer_shipping") or {}
    address = shipping.get("address") or invoice.get("customer_address") or {}
    if address.get("country") not in (None, "US") or not address.get("postal_code") or not address.get("state"):
        raise NoTaxAddressError(f"Invoice {invoice.get('id')} has no US address with a ZIP code and state")
    return Address(address.get("line1") or "", address.get("city") or "", address["state"], address["postal_code"])


def taxable_cents(line):
    """The line's amount after discounts, in cents."""
    discounts = sum(d["amount"] for d in line.get("discount_amounts") or [])
    return line["amount"] - discounts


def jurisdiction_name(result):
    """ZIP tables use upper-case names (SEATTLE -> Seattle); address sources are already readable."""
    return result.region.title() if result.source == "zip5" else result.region


def tax_amounts_for(result):
    """Turn an engine TaxResult into Stripe's tax_amounts list for one line."""
    amounts = []
    for layer in result.balanced_layers():
        name = LAYER_NAME[layer.layer]
        kind = "single article tax" if layer.single_article else "sales tax"
        amounts.append({
            "amount": to_cents(layer.tax),
            "taxable_amount": to_cents(result.amount if layer.taxable is None else layer.taxable),
            "tax_rate_data": {
                "display_name": f"{name} {kind}",
                "description": f"{name} {kind}, {result.region}",
                "percentage": float(layer.rate * 100),
                "inclusive": False,
                "tax_type": "sales_tax",
                "jurisdiction": (result.state if layer.layer == "state"
                                 else layer.jurisdiction or jurisdiction_name(result)),
                "jurisdiction_level": STRIPE_LEVEL[layer.layer],
                "country": "US",
                "state": result.state,
            },
        })
    return amounts


def line_product_id(line):
    """The product behind an invoice line, from the current or the older API shape."""
    details = (line.get("pricing") or {}).get("price_details") or {}
    product = details.get("product") or (line.get("price") or {}).get("product")
    return product.get("id") if isinstance(product, dict) else product


def line_category(client, line):
    """The line's SST product category, e.g. "food_and_food_ingredients".

    In order: "tax_category" metadata on the line, on the invoice item it came from,
    or on its product; else the product's Stripe tax code (txcd_...); else "general".
    """
    metadata = line.get("metadata") or {}
    if CATEGORY_KEY not in metadata:
        item_id = ((line.get("parent") or {}).get("invoice_item_details") or {}).get("invoice_item")
        if item_id:
            metadata = plain(client.v1.invoice_items.retrieve(item_id)).get("metadata") or {}
    if metadata.get(CATEGORY_KEY):
        return canonical_category(metadata[CATEGORY_KEY])
    product_id = line_product_id(line)
    if not product_id:
        return canonical_category(None)
    product = plain(client.v1.products.retrieve(product_id))
    category = (product.get("metadata") or {}).get(CATEGORY_KEY)
    return canonical_category(category or category_for_tax_code(product.get("tax_code")))


def add_tax_to_invoice(client, engine, invoice_id, memo=None):
    """Calculate and set tax on every line of a draft invoice. Returns total tax in cents.

    client is a stripe.StripeClient; engine is a taxengine.TaxEngine. Each line's
    product category comes from line_category(); lines in the "delivery_charges"
    category are delivery charges.
    """
    invoice = plain(client.v1.invoices.retrieve(invoice_id))
    if invoice["status"] != "draft":
        raise ValueError(f"Invoice {invoice_id} is {invoice['status']}; tax can only be set on drafts")
    if (invoice.get("automatic_tax") or {}).get("enabled"):
        raise ValueError(f"Invoice {invoice_id} has 'Collect tax automatically' (Stripe Tax) on; "
                         "turn it off so this engine can set the tax")
    address = invoice_street_address(invoice)
    zip_code, state = address.zip_code, address.state

    lines = [plain(line) for line in client.v1.invoices.line_items.list(invoice_id, {"limit": 100}).auto_paging_iter()]
    lines = [line for line in lines if taxable_cents(line) > 0]    # credits and free lines carry no tax
    categories = {line["id"]: line_category(client, line) for line in lines}
    goods = [CartLine(line["id"], to_dollars(taxable_cents(line)), category=categories[line["id"]],
                      articles=line.get("quantity") or 1)
             for line in lines if categories[line["id"]] != SHIPPING]

    taxes = {t.line_id: t for t in calculate_cart(engine, zip_code, state, goods, address=address).lines}
    for line in lines:
        if categories[line["id"]] == SHIPPING:
            shipping = calculate_cart(engine, zip_code, state, goods, shipping=to_dollars(taxable_cents(line)),
                                      address=address).shipping
            taxes[line["id"]] = shipping

    by_id = {line["id"]: line for line in lines}
    record = record_for(taxes.values(), lines, engine.rate_version)
    record[NOTE_KEY] = untaxed_note(taxes.values(), by_id)
    write_record(client, invoice, record)

    total = 0
    for line_id, line_tax in taxes.items():
        amounts = tax_amounts_for(line_tax.tax) if line_tax.taxable else []
        total += sum(a["amount"] for a in amounts)
        wanted = sorted((a["amount"], a["taxable_amount"]) for a in amounts)
        # Skip when the tax is already right. Each write makes Stripe send another
        # event, so writing the same tax again would loop. memo remembers what we
        # last wrote, for a line whose tax Stripe reports in a shape we don't read.
        # It is used only when the line shows no tax at all: each server instance has
        # its own memo, so it can be out of date when another instance wrote since
        # (e.g. quantity 3, then 10, then 3 again left the tax for 10 on the line).
        current = current_tax(by_id[line_id])
        if current == wanted or (not current and memo is not None and memo.get((invoice_id, line_id)) == wanted):
            continue
        # An empty string removes tax that is no longer due (e.g. the item became exempt).
        client.v1.invoices.line_items.update(invoice_id, line_id, {"tax_amounts": amounts or ""})
        if memo is not None:
            memo[(invoice_id, line_id)] = wanted
    return total


def location_code(region):
    """'BELLEVUE RTA (1704)' -> '1704', 'Franklin County (049)' -> '049'; '' when the
    rate came from the ZIP table."""
    found = re.search(r"\((\d{3,5})\)\s*$", region or "")
    return found.group(1) if found else ""


def record_for(line_taxes, lines, rate_version=""):
    """What the monthly report needs about one invoice, as Stripe metadata (strings).

    gross: every line after discounts; taxable: the taxed part; state/local: the tax,
    split as on the invoice. The location is the DOR location code when the rate came
    from the street address, else empty (the ZIP-table region is kept in jurisdiction).
    """
    gross = sum(taxable_cents(line) for line in lines)
    taxable = state = local = 0
    jurisdiction, source, us_state = "", "", ""
    for t in line_taxes:
        us_state = us_state or t.tax.state
        if not t.taxable:
            continue
        jurisdiction, source = t.tax.region, t.tax.source
        rate_version = t.tax.rate_version or rate_version
        for a in tax_amounts_for(t.tax):
            if a["tax_rate_data"]["jurisdiction_level"] == "state":
                state += a["amount"]
            else:
                local += a["amount"]
        taxable += to_cents(t.tax.amount)
    values = {
        "state": us_state, "location": location_code(jurisdiction), "jurisdiction": jurisdiction,
        "source": source, "gross_cents": gross, "taxable_cents": taxable,
        "state_tax_cents": state, "local_tax_cents": local, "rates": rate_version,
    }
    return {RECORD_PREFIX + k: str(v) for k, v in values.items()}


def untaxed_note(line_taxes, lines):
    """Why lines got no tax, for the business: "" when every line is taxed.

    lines: {line id: Stripe invoice line}. Shipping is left out: its rule follows
    the goods it ships, and an untaxed shipping line is explained by them."""
    from taxengine.states import state_names     # the adapter builds on the states, not the other way
    names = state_names()
    exempt, uncollected = [], set()
    for t in line_taxes:
        if t.category == SHIPPING or t.tax.total_tax:
            continue
        state = names.get(t.tax.state, t.tax.state)
        if t.taxable:       # a taxable product in a state the business doesn't collect in
            uncollected.add(state)
            continue
        label = (lines.get(t.line_id) or {}).get("description") or "a line"
        exempt.append(f"{label} ({t.category.replace('_', ' ')}) is exempt in {state}")
    parts = exempt + [f"the app isn't set to collect tax in {state} (App settings)" for state in sorted(uncollected)]
    if not parts:
        return ""
    note = "Not taxed: " + "; ".join(parts) + "."
    return note if len(note) <= NOTE_LIMIT else note[:NOTE_LIMIT - 3] + "..."


def write_record(client, invoice, record):
    """Save the record on the invoice, unless it is already there (a write sends another event).

    A problem noted earlier (see set_problem()) is removed in the same write.
    """
    current = invoice.get("metadata") or {}
    if current.get(PROBLEM_KEY):
        record = {**record, PROBLEM_KEY: ""}        # "" deletes a metadata key
    if all((current.get(k) or "") == v for k, v in record.items()):
        return
    client.v1.invoices.update(invoice["id"], {"metadata": record})


def set_problem(client, invoice_id, text, current=None):
    """Note on the invoice why tax wasn't added. current: the invoice's metadata, if known.

    Writes only when the text changed: each write makes Stripe send another event.
    """
    if current is None:
        current = plain(client.v1.invoices.retrieve(invoice_id)).get("metadata") or {}
    if (current.get(PROBLEM_KEY) or "") == text:
        return
    client.v1.invoices.update(invoice_id, {"metadata": {PROBLEM_KEY: text}})


def problem_text(error):
    """What the business should read for an error from add_tax_to_invoice()."""
    if isinstance(error, NoTaxAddressError):
        return ("No tax added: the customer has no US address with a ZIP code and state. "
                "Add a billing or shipping address to the customer.")
    if isinstance(error, UnknownZipError):
        return f"No tax added: {error}. Check the customer's ZIP code and state."
    return f"No tax added: {error}"


def current_tax(line):
    """The (amount, taxable_amount) pairs of the tax already on a line, sorted."""
    taxes = line.get("taxes") or line.get("tax_amounts") or []
    return sorted((t.get("amount"), t.get("taxable_amount")) for t in taxes)


# Webhook events that can change the tax on a draft invoice.
# Stripe has no "invoiceitem.updated" event: a changed item arrives as invoice.updated.
# customer.updated: a draft shows the customer's current address, but Stripe sends no
# invoice event when that address changes, so the customer's drafts are re-taxed here.
EVENTS = ("invoice.created", "invoice.updated", "invoiceitem.created", "invoiceitem.deleted", "customer.updated")
CUSTOMER_TAX_FIELDS = ("address", "shipping")     # customer fields that change which tax is due


def invoice_to_tax(event):
    """The draft invoice id an event is about, or None if there is nothing to do."""
    obj = event["data"]["object"]
    # invoice.updated covers edits the Dashboard makes to a draft's lines directly
    # (e.g. changing a price) and switching "Collect tax automatically" off.
    if event["type"] in ("invoice.created", "invoice.updated"):
        if obj.get("status") == "draft" and not (obj.get("automatic_tax") or {}).get("enabled"):
            return obj["id"]
        return None
    if event["type"].startswith("invoiceitem."):
        invoice = obj.get("invoice")
        return invoice if isinstance(invoice, str) else (invoice or {}).get("id")
    return None


_WRITTEN = {}    # (invoice id, line id) -> tax last written by handle_event


def automatic_tax_draft(event):
    """The id of a draft invoice that has Stripe Tax on (so this engine can't tax it), else None."""
    obj = event["data"]["object"]
    if (event["type"] in ("invoice.created", "invoice.updated") and obj.get("status") == "draft"
            and (obj.get("automatic_tax") or {}).get("enabled")):
        return obj["id"]
    return None


def handle_event(client, engine, event, memo=_WRITTEN):
    """Add or refresh the tax on the invoice an event is about. Returns a log line."""
    auto = automatic_tax_draft(event)
    if auto and event["type"] == "invoice.created":
        # Off by default: a new draft with Stripe Tax on is switched to this engine.
        # Turning it back on later (invoice.updated) is the business's choice, and kept.
        client.v1.invoices.update(auto, {"automatic_tax": {"enabled": False}})
        return tax_invoice(client, engine, auto, event, memo)
    if auto:
        set_problem(client, auto, AUTOMATIC_TAX_PROBLEM, event["data"]["object"].get("metadata") or {})
        return f"{auto}: no tax added: Stripe Tax is on"
    customer_drafts = changed_customer_drafts(client, event)
    if customer_drafts is not None:
        notes = [tax_invoice(client, engine, invoice_id, event, memo) for invoice_id in customer_drafts]
        return "; ".join(note for note in notes if note) or None
    invoice_id = invoice_to_tax(event)
    if not invoice_id:
        return None
    return tax_invoice(client, engine, invoice_id, event, memo)


def changed_customer_drafts(client, event):
    """For a customer.updated event that changed the address: that customer's draft invoices
    (ids) to re-tax, leaving out Stripe Tax ones. None for any other event."""
    if event["type"] != "customer.updated":
        return None
    previous = (event["data"].get("previous_attributes") or {})
    if not any(field in previous for field in CUSTOMER_TAX_FIELDS):
        return []
    customer = event["data"]["object"]["id"]
    drafts = client.v1.invoices.list({"customer": customer, "status": "draft", "limit": 100}).auto_paging_iter()
    return [invoice["id"] for invoice in map(plain, drafts)
            if not (invoice.get("automatic_tax") or {}).get("enabled")]


def tax_invoice(client, engine, invoice_id, event, memo):
    """Tax one draft invoice, noting on it why if that isn't possible. Returns a log line."""
    try:
        cents = add_tax_to_invoice(client, engine, invoice_id, memo)
        return f"{invoice_id}: tax {cents / 100:.2f} ({event['type']})"
    except (NoTaxAddressError, LookupError) as e:
        set_problem(client, invoice_id, problem_text(e))
        return f"{invoice_id}: no tax added: {e}"
    except ValueError as e:     # e.g. already finalized: tax can only change on drafts
        return f"{invoice_id}: {e}"
