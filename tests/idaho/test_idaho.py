"""Idaho: 6% everywhere, resort cities included, and its product rules. No network."""

import unittest
from decimal import Decimal

from adapters.stripe_invoice_tax import tax_amounts_for
from taxengine import Address, CartLine, TaxEngine, calculate_cart
from taxengine.shared.tax_calculator import UnknownZipError
from taxengine.states.idaho import SETUP as idaho

D = Decimal


class IdahoTest(unittest.TestCase):
    def setUp(self):
        self.engine = TaxEngine(collect_in={"ID"}, resolvers={"ID": idaho.address_resolver()})

    def address(self, zip_code, city):
        return Address("1 Main St", city, "ID", zip_code)

    def test_one_rate_everywhere(self):
        for zip_code, city in (("83702", "Boise"), ("83814", "Coeur d'Alene"), ("83201", "Pocatello"),
                               ("83353", "Sun Valley"), ("83340", "Ketchum"), ("83638", "McCall"),  # resort cities
                               ("99128", "Farmington"), ("97913", "Nyssa")):   # Washington and Oregon ZIPs reaching in
            with self.subTest(zip_code):
                result = self.engine.calculate(zip_code, "100", "ID", address=self.address(zip_code, city))
                self.assertEqual((result.total_tax, result.region), (D("6.00"), "Idaho"))

    def test_a_wyoming_zip_with_an_idaho_prefix_is_refused(self):
        with self.assertRaises(UnknownZipError):
            self.engine.calculate("83414", "100", "ID")

    def test_product_rules(self):
        cart = calculate_cart(self.engine, "83702", "ID", [
            CartLine("bread", D("100"), category="food_and_food_ingredients"),
            CartLine("prescription", D("100"), category="prescription_drugs"),
            CartLine("aspirin", D("100"), category="over_the_counter_drugs"),
            CartLine("shirt", D("100"), category="clothing"),
            CartLine("movie", D("100"), category="digital_audio_visual_works"),
            CartLine("disc", D("100"), category="prewritten_software"),
            CartLine("download", D("100"), category="prewritten_software_electronic"),
            CartLine("app", D("100"), category="software_as_a_service"),
            CartLine("news", D("100"), category="digital_newspapers"),
            CartLine("newspaper", D("100"), category="printed_newspapers"),
        ], shipping="10", address=self.address("83702", "Boise"))
        self.assertEqual({l.line_id for l in cart.lines if l.tax.total_tax},
                         {"bread", "aspirin", "shirt", "movie", "disc", "newspaper"})
        self.assertEqual({l.tax.total_tax for l in cart.lines if l.tax.total_tax}, {D("6.00")})
        self.assertEqual(cart.shipping.tax.total_tax, D("0.00"))    # billed separately

    def test_the_invoice_shows_one_line(self):
        result = self.engine.calculate("83702", "100", "ID", address=self.address("83702", "Boise"))
        self.assertEqual([(l["amount"], l["tax_rate_data"]["jurisdiction"]) for l in tax_amounts_for(result)],
                         [(600, "ID")])


if __name__ == "__main__":
    unittest.main()
