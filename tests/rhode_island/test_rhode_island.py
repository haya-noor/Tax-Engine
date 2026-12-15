"""Rhode Island: one 7% rate everywhere, from its SST rate file (a flat-rate SST state),
and clothing exempt up to $250 an item. No network."""

import unittest
from decimal import Decimal

from taxengine import CartLine, TaxEngine, calculate_cart
from taxengine.states.rhode_island import SETUP as rhode_island

D = Decimal


class RhodeIslandTest(unittest.TestCase):
    def setUp(self):
        if not rhode_island.rates_ready():
            self.skipTest("no Rhode Island rate file in sst-files/")
        self.engine = TaxEngine(collect_in={"RI"}, resolvers={"RI": rhode_island.address_resolver()})

    def taxes(self, *lines, shipping=0):
        cart = calculate_cart(self.engine, "02903", "RI", list(lines), shipping=shipping)
        return {l.line_id: l.tax.total_tax for l in cart.lines}, cart

    def test_every_address_gets_the_state_rate(self):
        for zip_code in ("02903", "02840", "02860"):      # Providence, Newport, Pawtucket
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "RI")
                self.assertEqual((result.combined_rate, result.total_tax, result.region),
                                 (D("0.07"), D("7.00"), "Rhode Island"))

    def test_clothing_is_taxed_only_above_250_an_item(self):
        taxes, cart = self.taxes(
            CartLine("shirt", D("100"), category="clothing"),
            CartLine("suit", D("275"), category="clothing"),             # the regulation's example: $1.75
            CartLine("coats", D("300"), quantity=2, category="clothing"),  # $50 over, twice
            CartLine("cheap-coats", D("300"), quantity=2, discount=D("120"), category="clothing"),  # $240 each
        )
        self.assertEqual(taxes, {"shirt": D("0.00"), "suit": D("1.75"), "coats": D("7.00"), "cheap-coats": D("0.00")})
        suit = cart.lines[1]
        self.assertEqual((suit.taxable, suit.tax.amount), (True, D("25.00")))
        self.assertEqual(cart.lines[0].tax.region, "exempt: clothing up to $250 an item")

    def test_product_rules(self):
        taxes, cart = self.taxes(
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("candy", D("100"), category="candy"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("movie", D("100"), category="digital_audio_visual_works"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("paper", D("100"), category="printed_newspapers"),
            shipping="10")
        self.assertEqual(taxes, {"bread": D("0.00"), "candy": D("7.00"), "aspirin": D("7.00"), "movie": D("7.00"),
                                 "app": D("7.00"), "paper": D("0.00")})
        # shipping is taxed in the share of taxed goods: $400 of $600, so $6.67 of the $10
        self.assertEqual(cart.shipping.tax.total_tax, D("0.47"))


if __name__ == "__main__":
    unittest.main()
