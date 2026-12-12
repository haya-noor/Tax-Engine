"""Tennessee: rates from its SST files in taxengine/states/tennessee/sst-files/, groceries at
the 4% state food rate, and the single article rule. No network.

Expected rates are Tennessee's posted rates for Q1 2027 (state 7% plus local up to 2.75%;
Nashville adds a 0.5% transit surcharge)."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from adapters.stripe_monthly_report import credited
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.states.tennessee import SETUP as tennessee

D = Decimal


class TennesseeTest(unittest.TestCase):
    def setUp(self):
        if not tennessee.rates_ready():
            self.skipTest("no Tennessee files in sst-files/")
        self.engine = TaxEngine(collect_in={"TN"}, resolvers={"TN": tennessee.address_resolver()})

    def test_big_cities(self):
        for zip_code, region, rate in [("37203", "Nashville-Davidson", "0.0975"),
                                       ("38103", "City of Memphis", "0.0975"),
                                       ("37902", "City of Knoxville", "0.0925")]:
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "TN")
                self.assertEqual((result.region, result.combined_rate), (region, D(rate)))

    def test_single_article_caps_local_tax_and_adds_the_state_single_article_tax(self):
        # A $2,500 TV in Nashville: 7% state on $2,500, 2.75% local on the first $1,600,
        # and 2.75% state single article tax on the $900 between $1,600 and $2,500.
        result = self.engine.calculate("37203", "2500", "TN", articles=1)
        self.assertEqual(result.total_tax, D("243.75"))
        lines = [(a["tax_rate_data"]["display_name"], a["amount"], a["taxable_amount"]) for a in tax_amounts_for(result)]
        self.assertEqual(lines, [("State sales tax", 17500, 250000), ("City sales tax", 3600, 160000),
                                 ("Special district sales tax", 800, 160000),
                                 ("State single article tax", 2475, 90000)])

    def test_cap_is_per_article_and_not_for_digital_goods(self):
        cart = calculate_cart(self.engine, "37203", "TN", [
            CartLine("laptops", D("1000"), quantity=3),                                 # each under $1,600
            CartLine("tv", D("5000")),                                                  # above $3,200
            CartLine("movie", D("2000"), category="digital_audio_visual_works"),        # no cap
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
        ])
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"laptops": D("292.50"), "tv": D("350.00") + D("44.00") + D("44.00"),
                          "movie": D("195.00"), "bread": D("6.25")})

    def test_monthly_report_counts_the_taxable_amount_once(self):
        taxes = [a for a in tax_amounts_for(self.engine.calculate("37203", "2500", "TN", articles=1))]
        note = {"total_excluding_tax": 250000, "total_taxes": [
            {"amount": a["amount"], "taxable_amount": a["taxable_amount"],
             "tax_rate_details": {"tax_rate": {"jurisdiction_level": a["tax_rate_data"]["jurisdiction_level"],
                                               "display_name": a["tax_rate_data"]["display_name"]}}}
            for a in taxes]}
        self.assertEqual(credited(note, {})["taxable"], 250000)

    def test_every_zip_has_a_rate(self):
        resolver = tennessee.address_resolver()
        for zip_code in resolver.files().zip5:
            row = resolver.resolve(Address("", "", "TN", zip_code))
            self.assertTrue(D("0.085") <= row.combined <= D("0.1"), (zip_code, row.combined))


if __name__ == "__main__":
    unittest.main()
