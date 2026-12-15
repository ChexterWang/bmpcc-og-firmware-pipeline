"""Where "Flash stock firmware" gets the stock image from.

Needs ``BMPCC_STOCK`` (the stock data-bd73.bin) like the other image tests.
"""

import os
import shutil
import tempfile
import unittest

try:
    from bmpcc_pipeline.gui import find_stock_source
except ImportError:  # no Tk
    find_stock_source = None

STOCK = os.environ.get("BMPCC_STOCK")


@unittest.skipUnless(find_stock_source and STOCK and os.path.exists(STOCK),
                     "needs Tk and BMPCC_STOCK")
class FindStockSource(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.backup = os.path.join(self.dir, "data-bd73.stock.bin")

    def _write(self, path, data):
        with open(path, "wb") as f:
            f.write(data)

    def test_nothing_available(self):
        self.assertEqual(find_stock_source(self.dir, ""), "")
        self.assertEqual(find_stock_source(self.dir, os.path.join(self.dir, "missing.bin")), "")

    def test_backup_is_used(self):
        shutil.copy(STOCK, self.backup)
        self.assertEqual(find_stock_source(self.dir, ""), os.path.abspath(self.backup))

    def test_chosen_image_is_used_without_backup(self):
        self.assertEqual(find_stock_source(self.dir, STOCK), os.path.abspath(STOCK))

    def test_modified_backup_is_ignored(self):
        with open(STOCK, "rb") as f:
            data = bytearray(f.read())
        data[100] ^= 0xFF
        self._write(self.backup, bytes(data))
        self.assertEqual(find_stock_source(self.dir, ""), "")
        self.assertEqual(find_stock_source(self.dir, STOCK), os.path.abspath(STOCK))

    def test_modified_chosen_image_is_ignored(self):
        other = os.path.join(self.dir, "other.bin")
        self._write(other, b"not firmware")
        self.assertEqual(find_stock_source(self.dir, other), "")


if __name__ == "__main__":
    unittest.main()
