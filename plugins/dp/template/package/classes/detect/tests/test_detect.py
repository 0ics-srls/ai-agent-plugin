"""Unit tests: no network, no database, no paid call. Run: python -m unittest discover -s tests (from the class folder, PYTHONPATH=src)."""
import unittest

import detect
from proc import ProcError


class DetectTests(unittest.TestCase):
    params = {"csvUrl": "https://example.org/data.csv", "dryRun": True}

    def test_first_run_emits_one_item(self):
        result = detect.run(dict(self.params))
        self.assertEqual(len(result["items"]), 1)
        self.assertTrue(result["items"][0]["key"].startswith("https://example.org/data.csv|"))

    def test_second_run_with_state_emits_nothing(self):
        first = detect.run(dict(self.params))
        second = detect.run(dict(self.params, state=first["state"]))
        self.assertEqual(second["items"], [])

    def test_bad_url_is_a_config_error(self):
        with self.assertRaises(ProcError) as caught:
            detect.run({"csvUrl": "ftp://x", "dryRun": True})
        self.assertEqual(caught.exception.code, "config_error")


if __name__ == "__main__":
    unittest.main()
