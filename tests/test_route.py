import unittest

from ops.route_ready import acceptable


class RouteTests(unittest.TestCase):
    def test_same_address_is_refused(self):
        self.assertFalse(acceptable("80.65.208.59", "80.65.208.59"))

    def test_known_bad_address_is_refused_even_if_direct_differs(self):
        self.assertFalse(acceptable("80.65.208.59", "1.2.3.4"))

    def test_a_different_address_is_accepted(self):
        self.assertTrue(acceptable("157.51.235.5", "80.65.208.59"))

    def test_empty_is_refused(self):
        self.assertFalse(acceptable("", "80.65.208.59"))


if __name__ == "__main__":
    unittest.main()
