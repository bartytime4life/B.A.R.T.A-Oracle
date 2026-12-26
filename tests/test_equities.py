import unittest
from equities import convert

PRICES = b"date,open,high,low,close,volume\n2020-08-06,10,10,10,10,1\n2020-08-07,9,9,9,9,1\n2020-08-13,3,3,3,3,1"
HEADER = b"date,dividend_cents,payment_date,new_shares,old_shares\n"


class TestImport(unittest.TestCase):
    def test_join(self):
        r = convert("TEST", "Synthetic", PRICES, HEADER+b"2020-08-07,100,2020-08-13,1,1\n2020-08-13,0,,3,1")
        self.assertEqual(r["bars"][1]["close"], 9)
        self.assertEqual(r["rows"][1], ["2020-08-07", 900, 100, "2020-08-13", 1, 1])
        self.assertEqual(r["rows"][2], ["2020-08-13", 300, 0, None, 3, 1])
        self.assertEqual(len(r["inputSha256"]), 2)

    def test_unmatched_or_ambiguous(self):
        for event in [b"2020-08-07,50,2020-08-12,1,1", b"2020-08-10,0,,3,1",
                      b"2020-08-07,50,2020-08-13,3,1", b"2020-08-13,0,,3,0",
                      b"2020-08-13,0,,3,1\n2020-08-13,0,,3,1"]:
            with self.assertRaises(ValueError):
                convert("TEST", "Synthetic", PRICES, HEADER+event)
