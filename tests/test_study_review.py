"""Keeps the numbers in docs/STUDY-REVIEW.md equal to the saved receipts."""
import unittest

import study_review as review

GUIDE=(review.ac.rc.ROOT/"docs/STUDY-REVIEW.md").read_text(encoding="utf-8").replace("\u2212","-")


class StudyReview(unittest.TestCase):
    def said(self,low,high,places):
        self.assertIn(f"{low:.{places}f} to {high:+.{places}f}",GUIDE)

    def test_trajectories_range_includes_zero(self):
        found=review.trajectories()
        self.assertTrue(found["interval"][0]<0<found["published"][0])
        self.assertEqual(round(found["effective"]),12)
        self.said(*found["interval"],5)

    def test_population_gain_is_not_shown(self):
        found=review.population()
        self.assertEqual(found["unknown"],85)
        self.said(*found["bounds"],4)
        for name in ("earlierRows","constant"):
            self.assertTrue(found[name]["interval"][0]<0<found[name]["interval"][1])
            self.said(*found[name]["interval"],4)
        for name in ("sameYears","earlierRows","constant"):
            self.assertIn(f"{-found[name]['delta']:.4f}",GUIDE)

    def test_counts(self):
        self.assertEqual(review.training_years(),{"2012":(653,473),"2013":(224,4)})
        self.assertEqual(review.uses(),12)
        found=review.coverage()
        self.assertEqual([v[:2] for v in found.values()],[(64,33),(64,47),(64,43)])
        self.assertEqual([round(x*100) for x in found["G"][2][0]],[26,79])
        self.assertEqual([f"{f([v[3] for v in found.values()]):.3f}" for f in (min,max)],["0.313","0.352"])


if __name__=="__main__":
    unittest.main()
