"""The free trial: counted from the first install, shown on the settings page, cutoff off by default."""

import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend.account_store import Account, MemoryStore, SupabaseStore
from backend.event_router import EventRouter
from backend.trial import TRIAL_DAYS, plan_status, trial_end, trial_ended
from taxengine import TaxEngine

FIXTURES = Path(__file__).parent / "fixtures" / "rates"
INSTALLED = datetime(2026, 12, 3, 18, 0, tzinfo=timezone.utc)


def account(**changes):
    return Account("acct_1", installed_at=INSTALLED, **changes)


class TrialTest(unittest.TestCase):
    def test_trial_is_90_days_from_install(self):
        self.assertEqual(trial_end(account()), INSTALLED + timedelta(days=TRIAL_DAYS))
        status = plan_status(account(), now=INSTALLED + timedelta(days=16, hours=1))
        self.assertEqual(status, {"status": "trial", "taxing": True, "trial_days": 90,
                                  "trial_ends": "2027-03-03", "days_left": 74})

    def test_last_hours_still_count_as_a_day(self):
        status = plan_status(account(), now=trial_end(account()) - timedelta(hours=3))
        self.assertEqual((status["status"], status["days_left"]), ("trial", 1))

    def test_ended_trial_keeps_taxing_unless_the_cutoff_is_on(self):
        later = INSTALLED + timedelta(days=91)
        self.assertTrue(trial_ended(account(), now=later))
        self.assertEqual(plan_status(account(), now=later)["status"], "trial_ended")
        self.assertTrue(plan_status(account(), now=later)["taxing"])
        self.assertFalse(plan_status(account(), cutoff=True, now=later)["taxing"])
        self.assertEqual(plan_status(account(), now=later)["days_left"], 0)

    def test_paid_and_free_plans_never_end(self):
        later = INSTALLED + timedelta(days=400)
        for plan in ("paid", "free"):
            self.assertFalse(trial_ended(account(plan=plan), now=later))
            self.assertEqual(plan_status(account(plan=plan), cutoff=True, now=later), {"status": plan, "taxing": True})

    def test_trial_end_can_be_moved_by_hand(self):
        moved = datetime(2027, 6, 30, tzinfo=timezone.utc)
        self.assertEqual(trial_end(account(trial_ends_at=moved)), moved)
        self.assertFalse(trial_ended(account(trial_ends_at=moved), now=INSTALLED + timedelta(days=100)))

    def test_unknown_install_date_never_ends(self):
        self.assertFalse(trial_ended(Account("acct_1"), now=INSTALLED + timedelta(days=1000)))
        self.assertNotIn("days_left", plan_status(Account("acct_1")))


class StoreTest(unittest.TestCase):
    def test_reinstall_does_not_restart_the_trial(self):
        store = MemoryStore()
        first = store.installed("acct_1").installed_at
        store.uninstalled("acct_1")
        self.assertEqual(store.installed("acct_1").installed_at, first)

    def test_supabase_rows_with_and_without_the_plan_columns(self):
        replies = [[{"account_id": "acct_1", "installed_at": "2026-12-03T18:00:00.123456+00:00",
                     "plan": "paid", "trial_ends_at": None}],
                   [{"account_id": "acct_1", "installed_at": "2026-12-03T18:00:00Z"}]]     # before 002_plans.sql
        sent = []

        def send(method, url, headers, body):
            sent.append(json.loads(body) if body else None)
            return replies.pop(0)

        store = SupabaseStore("https://abc.supabase.co", "k", send=send)
        paid = store.get("acct_1")
        self.assertEqual((paid.plan, paid.installed_at.date().isoformat()), ("paid", "2026-12-03"))
        trial = store.get("acct_1")
        self.assertEqual((trial.plan, trial.installed_at), ("trial", INSTALLED))
        replies.append([{"account_id": "acct_1"}])
        store.installed("acct_1")
        self.assertNotIn("installed_at", sent[-1][0])   # so a reinstall keeps the first install date


class CutoffTest(unittest.TestCase):
    def router(self, cutoff):
        store = MemoryStore()
        store.installed("acct_1").installed_at = INSTALLED - timedelta(days=100)
        return EventRouter("sk_test_x", TaxEngine(FIXTURES), store, trial_cutoff=cutoff,
                           client_factory=lambda key, account=None: self.fail("no Stripe call expected"))

    def test_cutoff_stops_tax_after_the_trial(self):
        event = {"type": "invoice.created", "account": "acct_1", "data": {"object": {"id": "in_1", "status": "draft"}}}
        self.assertIn("free trial has ended", self.router(cutoff=True).handle(event))

    def test_cutoff_is_off_by_default(self):
        self.assertFalse(EventRouter("sk_test_x", None).trial_cutoff)


if __name__ == "__main__":
    unittest.main()
