"""The free trial: every business gets TRIAL_DAYS free from its first install.

The trial is counted from the account's installed_at (set once, on the first
install; a reinstall keeps it, so uninstalling and reinstalling doesn't restart
the trial). trial_ends_at, when set by hand in the database, overrides the end
date, e.g. to give one business more time.

Plans (the "plan" column):
    trial   the default: free until the trial ends
    paid    paying; never cut off (set by hand until payments exist)
    free    free for good, e.g. a pilot customer

Until payments exist, nobody is cut off when the trial ends: the settings page
just says so. Setting TAXENGINE_TRIAL_CUTOFF=1 on the server makes Tax Engine
stop taxing the invoices of businesses whose trial has ended.
"""

from datetime import datetime, timedelta, timezone

TRIAL_DAYS = 90     # about 3 months
TRIAL, PAID, FREE = "trial", "paid", "free"
PLANS = (TRIAL, PAID, FREE)


def now_utc():
    return datetime.now(timezone.utc)


def trial_end(account):
    """When the account's free trial ends (a UTC datetime), or None if its install date is unknown."""
    if account.trial_ends_at:
        return account.trial_ends_at
    if account.installed_at:
        return account.installed_at + timedelta(days=TRIAL_DAYS)
    return None


def trial_ended(account, now=None):
    """True when the account is on the trial plan and the trial is over."""
    end = trial_end(account)
    return account.plan == TRIAL and end is not None and (now or now_utc()) >= end


def plan_status(account, cutoff=False, now=None):
    """What the settings page shows about the plan, as a JSON-able dict.

    status is "trial", "trial_ended", "paid" or "free"; taxing says whether Tax Engine
    is still adding tax (False only when the trial ended and the cutoff is on).
    """
    now = now or now_utc()
    if account.plan in (PAID, FREE):
        return {"status": account.plan, "taxing": True}
    end = trial_end(account)
    out = {"status": "trial", "taxing": True, "trial_days": TRIAL_DAYS}
    if end is not None:
        out["trial_ends"] = end.date().isoformat()
        out["days_left"] = max(0, (end - now + timedelta(seconds=86399)).days)   # rounds up
        if now >= end:
            out["status"], out["taxing"] = "trial_ended", not cutoff
    return out


def parse_time(value):
    """A timestamptz from Supabase (ISO 8601 text) as an aware datetime, or None."""
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
