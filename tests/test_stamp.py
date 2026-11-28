"""The build clock must carry a UTC Z. Naive timestamps are what the site mislabeled as IST."""
import unittest
from datetime import datetime, timezone

import publish


class StampTests(unittest.TestCase):
    def test_utc_stamp_has_z(self):
        stamp = publish.utc_stamp(datetime(2026, 11, 28, 2, 30, 50, tzinfo=timezone.utc))
        self.assertEqual(stamp, "2026-11-28T02:30:50Z")

    def test_naive_clock_is_rejected(self):
        with self.assertRaises(ValueError):
            publish.utc_stamp(datetime(2026, 11, 28, 3, 30, 50))


if __name__ == "__main__":
    unittest.main()
