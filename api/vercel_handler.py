"""Vercel entry point for the Stripe webhook (see docs/hosting.md).

pyproject.toml points Vercel at `handler` below. It uses the same request
handling as stripe_tax_webhook.py. Settings come from the project's environment
variables: STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, TAXENGINE_COLLECT_IN,
SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, STRIPE_CONNECT_WEBHOOK_SECRET and
STRIPE_APP_SECRET (and optionally TAXENGINE_DOR_LOOKUP=0). Live mode needs
STRIPE_LIVE_SECRET_KEY and STRIPE_LIVE_CONNECT_WEBHOOK_SECRET (docs/hosting.md).
"""

import json
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from stripe_tax_webhook import BaseHandler, from_env, make_handler  # noqa: E402

logging.basicConfig(format="note: %(message)s")

try:
    _impl = make_handler(*from_env())
except ValueError as e:
    _problem = str(e)

    class _impl(BaseHandler):
        """Settings are missing: say so on every request instead of crashing.

        The reply is JSON with CORS headers, so the app's settings screen shows the
        problem instead of a bare "Failed to fetch".
        """

        def do_GET(self):
            self.reply(500, json.dumps({"error": f"server not configured: {_problem}"}), "application/json")

        do_POST = do_GET


class handler(_impl):
    """Vercel looks for a BaseHTTPRequestHandler subclass named handler."""
