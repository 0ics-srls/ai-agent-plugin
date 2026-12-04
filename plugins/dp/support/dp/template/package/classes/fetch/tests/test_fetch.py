"""Unit tests: no network, no database, no paid call. Run: python -m unittest discover -s tests (from the class folder, PYTHONPATH=src)."""
import unittest

import fetch
from proc import ProcError


class FetchTests(unittest.TestCase):
    def test_rows_are_keyed_and_hashed(self):
        rows = list(fetch.rows_of(b"id,name\n1,a\n2,b\n,skipped\n", "id"))
        self.assertEqual([r[0] for r in rows], ["1", "2"])
        self.assertNotEqual(rows[0][2], rows[1][2])

    def test_same_row_same_hash(self):
        self.assertEqual(list(fetch.rows_of(b"id,n\n1,a\n", "id")), list(fetch.rows_of(b"id,n\n1,a\n", "id")))

    def test_missing_key_column_is_a_config_error(self):
        with self.assertRaises(ProcError) as caught:
            list(fetch.rows_of(b"a,b\n1,2\n", "id"))
        self.assertEqual(caught.exception.code, "config_error")

    def test_npgsql_string_becomes_libpq(self):
        self.assertEqual(fetch.libpq("Host=h;Port=5432;Database=d;Username=u;Password=p"),
                         {"host": "h", "port": "5432", "dbname": "d", "user": "u", "password": "p"})

    def test_dry_run_writes_nothing(self):
        self.assertEqual(fetch.run({"items": [], "dryRun": True})["metrics"][f"written.{fetch.SCHEMA}.records"], 0)


if __name__ == "__main__":
    unittest.main()
