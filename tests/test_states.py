"""Checks every state folder in taxengine/states/ meets the same rules, so adding a
state is covered by these tests without writing new ones."""

import re
import unittest

from adapters.stripe_tax_codes import STRIPE_TAX_CODES
from taxengine import TaxEngine, load_taxability, state_names, taxability_files
from taxengine.shared.product_taxability import GENERAL, NONTAXABLE, SHIPPING
from taxengine.states import STATES, address_resolvers


class EveryStateTest(unittest.TestCase):
    def test_each_state_is_registered_with_its_code_and_name(self):
        self.assertIn("WA", STATES)
        for code, package in STATES.items():
            with self.subTest(code):
                self.assertRegex(code, r"^[A-Z]{2}$")
                self.assertEqual(package.STATE, code)
                self.assertTrue(package.NAME and package.NAME != code)
        self.assertEqual(state_names()["WA"], "Washington")

    def test_each_state_has_a_rule_file(self):
        self.assertEqual(sorted(taxability_files()), sorted(STATES))

    def test_every_rule_cites_an_official_source(self):
        for state, rules in load_taxability(taxability_files()).items():
            for name, rule in rules.items():
                with self.subTest(state=state, category=name):
                    self.assertTrue(rule.source.startswith("https://"))
                    if rule.basis == "sst":
                        self.assertTrue(rule.ref.isdigit())
                    elif rule.basis == "stripe":
                        self.assertRegex(rule.ref, r"^txcd_\d{8}$")
                    else:
                        self.assertEqual(rule.basis, "state_law")
                        self.assertTrue(rule.ref.strip())

    def test_every_state_has_the_basic_rules_and_every_mapped_stripe_code(self):
        for state, rules in load_taxability(taxability_files()).items():
            with self.subTest(state):
                for category in (GENERAL, NONTAXABLE, SHIPPING):
                    self.assertIn(category, rules)
                for code, category in STRIPE_TAX_CODES.items():
                    self.assertIn(category, rules, code)

    def test_each_resolver_is_for_its_own_state(self):
        engine_states = set()
        for code, resolver in address_resolvers().items():
            with self.subTest(code):
                self.assertIn(code, STATES)
                self.assertTrue(callable(getattr(resolver, "resolve", None)))
                engine_states.add(code)
        TaxEngine(collect_in=engine_states or None)     # loads without the shared ZIP tables


if __name__ == "__main__":
    unittest.main()
