"""Connecticut: one 6.35% rate set in statute, meals at 7.35%, business software at 1%,
luxury goods at 7.75%. No network."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import CartLine, TaxEngine, calculate_cart
from taxengine.shared.tax_calculator import UnknownZipError
from taxengine.states.connecticut import SETUP as connecticut

D = Decimal


class ConnecticutTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"CT"}, resolvers={"CT": connecticut.address_resolver()})

    def test_every_address_gets_the_state_rate(self):
        for zip_code in ("06103", "06510", "06901", "06830"):     # Hartford, New Haven, Stamford, Greenwich
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "CT")
                self.assertEqual((result.combined_rate, result.total_tax, result.region),
                                 (D("0.0635"), D("6.35"), "Connecticut"))

    def test_fishers_island_is_new_york(self):
        with self.assertRaises(UnknownZipError):
            self.engine.calculate("06390", "100", "CT")

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "06103", "CT", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("vitamins", D("100"), category="dietary_supplements"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("hot-meal", D("100"), category="prepared_food"),
            CartLine("e-book", D("100"), category="digital_books"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("business-app", D("100"), category="software_as_a_service_business"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ])
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"bread": D("0.00"), "candy": D("6.35"), "vitamins": D("0.00"), "aspirin": D("0.00"),
                          "hot-meal": D("7.35"), "e-book": D("6.35"), "app": D("6.35"),
                          "business-app": D("1.00"), "newspaper": D("0.00")})

    def test_luxury_goods_pay_7_75_percent_on_the_whole_price(self):
        cart = calculate_cart(self.engine, "06103", "CT", [
            CartLine("coat", D("1200"), category="clothing"),                       # over $1,000: 7.75% on $1,200
            CartLine("shirt", D("1000"), category="clothing"),                      # exactly $1,000: 6.35%
            CartLine("shoes", D("900"), quantity=2, category="clothing"),           # $1,800, but $900 an item: 6.35%
            CartLine("handbag", D("1500"), category="clothing_accessories"),
            CartLine("watch", D("800"), category="clothing_accessories"),
            CartLine("ring", D("6000"), category="jewelry"),                        # over $5,000: 7.75%
            CartLine("necklace", D("3000"), category="jewelry"),                    # under $5,000: 6.35%
        ])
        self.assertEqual({l.line_id: l.tax.total_tax for l in cart.lines},
                         {"coat": D("93.00"), "shirt": D("63.50"), "shoes": D("114.30"), "handbag": D("116.25"),
                          "watch": D("50.80"), "ring": D("465.00"), "necklace": D("190.50")})

    def test_shipping_is_taxed_in_the_share_of_taxed_goods(self):
        cart = calculate_cart(self.engine, "06103", "CT", [
            CartLine("shirt", D("60")), CartLine("bread", D("40"), category="food_and_food_ingredients"),
        ], shipping="10")
        self.assertEqual((cart.shipping.tax.amount, cart.shipping.tax.total_tax), (D("6.00"), D("0.38")))

    def test_a_meal_shows_one_state_line_at_its_own_rate_on_the_invoice(self):
        cart = calculate_cart(self.engine, "06103", "CT", [CartLine("hot-meal", D("20"), category="prepared_food")])
        [line] = tax_amounts_for(cart.lines[0].tax)
        self.assertEqual((line["amount"], line["tax_rate_data"]["percentage"], line["tax_rate_data"]["jurisdiction"]),
                         (147, 7.35, "CT"))


if __name__ == "__main__":
    unittest.main()
