"""The chance added to the best and worst cases. Uses only saved receipts."""
import re
import unittest

import missing_intervals as mi


class MissingIntervals(unittest.TestCase):
    def test_every_study_keeps_its_published_bounds(self):
        unknown=[]
        for study in mi.STUDIES:
            found=mi.interval(mi.rows(study))  # rows() refuses data that do not give the published bounds
            unknown.append(found["unknown"])
            (low,high),(left,right),(near,far)=found["bounds"],found["shown"],found["rejected"]
            self.assertTrue(left<near<low<0<high<far<right)
            self.assertEqual((found["n"],found["industries"]),(579,43))
        self.assertEqual(unknown,[202,193,170])

    def test_t_values_match_printed_tables(self):
        for df,expected in ((1,12.706),(4,2.776),(12,2.179),(30,2.042)):
            self.assertAlmostEqual(mi.solve(lambda x:mi.student(x,df)>=.975),expected,places=3)

    def test_a_shared_industry_counts_for_less(self):
        def made(sectors):
            return [dict(sector=s,y=i%2 if s<"c" else None,p=dict(forward=.3,frequency=.2)) for i,s in enumerate(sectors)]
        even=mi.interval(made("abcd"*10))
        uneven=mi.interval(made("a"*34+"bbccdd"))
        self.assertAlmostEqual(even["effective"],4)
        self.assertLess(uneven["effective"],2)

    def test_page_and_guide_show_these_numbers(self):
        script=(mi.cr.ROOT/"web/chronology.js").read_text(encoding="utf-8")
        shown=re.search(r"withChance=\[([^,]+),([^\]]+)\]",script)
        guide=(mi.cr.ROOT/"docs/CHRONOLOGY.md").read_text(encoding="utf-8").replace("\u2212","-")
        for study in mi.STUDIES:
            found=mi.interval(mi.rows(study))
            if study=="v12":
                self.assertEqual([round(x,6) for x in found["shown"]],[float(x) for x in shown.groups()])
            for pair in (found["bounds"],found["shown"]):
                self.assertIn(f"{pair[0]:.5f} to {pair[1]:+.5f}",guide)


if __name__=="__main__":
    unittest.main()
