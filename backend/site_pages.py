"""Public pages for the Stripe App Marketplace listing: /privacy, /terms and /support.

Stripe requires a privacy policy URL and a support channel for every public app
(https://docs.stripe.com/stripe-apps/listing-guidelines). The page text lives in
site/*.html; this wraps it in a plain layout and fills in the details below from
environment variables, so the company name and support email can be set in
Vercel without changing code:

    TAXENGINE_COMPANY         the legal name of the business that publishes the app
    TAXENGINE_SUPPORT_EMAIL   where users write for help
    TAXENGINE_RESPONSE_TIME   e.g. "2 business days"
    TAXENGINE_PRICING         one sentence on the price
"""

import html
import os
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
UPDATED = "December 2, 2026"
PAGES = {"/privacy": ("privacy.html", "Privacy policy"),
         "/terms": ("terms.html", "Terms of service"),
         "/support": ("support.html", "Support")}

LAYOUT = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · Tax Engine</title>
<style>
  body {{ font: 16px/1.6 system-ui, -apple-system, "Segoe UI", sans-serif; color: #1a1f36; background: #fff;
         max-width: 720px; margin: 0 auto; padding: 24px 16px 64px; }}
  header {{ display: flex; gap: 16px; align-items: baseline; border-bottom: 1px solid #e3e8ee; padding-bottom: 12px; }}
  header strong {{ font-size: 18px; }} header a {{ color: #635bff; text-decoration: none; font-size: 14px; }}
  h1 {{ font-size: 28px; margin: 24px 0 4px; }} h2 {{ font-size: 19px; margin-top: 28px; }} h3 {{ font-size: 16px; }}
  .meta {{ color: #697386; margin-top: 0; }} code {{ background: #f6f8fa; padding: 1px 4px; border-radius: 4px; }}
  a {{ color: #635bff; }}
</style></head>
<body><header><strong>Tax Engine</strong><a href="/support">Support</a><a href="/privacy">Privacy</a><a href="/terms">Terms</a></header>
<main>{body}</main></body></html>
"""


def details():
    env = os.environ.get
    email = env("TAXENGINE_SUPPORT_EMAIL", "").strip()
    return {
        "COMPANY": html.escape(env("TAXENGINE_COMPANY", "").strip() or "the Tax Engine team"),
        "SUPPORT_EMAIL": f'<a href="mailto:{html.escape(email)}">{html.escape(email)}</a>' if email
                         else "the email on our Stripe App Marketplace listing",
        "RESPONSE_TIME": html.escape(env("TAXENGINE_RESPONSE_TIME", "").strip() or "2 business days"),
        "PRICING": html.escape(env("TAXENGINE_PRICING", "").strip()
                               or "Tax Engine is free while it is in its launch period. Before any charge starts "
                                  "we will show the price on our Marketplace listing and tell installed businesses "
                                  "in advance; nothing is charged without your agreement."),
        "UPDATED": UPDATED,
    }


def render(path):
    """(status, html) for a public page, or None if path is not one."""
    page = PAGES.get(path.rstrip("/") or path)
    if not page:
        return None
    filename, title = page
    body = (SITE / filename).read_text(encoding="utf-8")
    for key, value in details().items():
        body = body.replace("{{" + key + "}}", value)
    return 200, LAYOUT.format(title=title, body=body)
