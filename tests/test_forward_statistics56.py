"""Independent scoring checks using score-test inversion and sliding sums.

Only the published CPI development panels and generated examples are used.
"""
from datetime import date, timedelta
import math
from statistics import mean, NormalDist
import unittest

import forecast55 as model


def limits(hits, n):
    # Invert the binomial score test, without using the production Wilson formula.
    q = NormalDist().inv_cdf(.975)
    center = hits/n
    edges = []
    for boundary in (0., 1.):
        inside, outside = center, boundary
        for _ in range(60):
            p = (inside+outside)/2
            if abs(hits-n*p) <= q*math.sqrt(n*p*(1-p)):
                inside = p
            else:
                outside = p
        edges.append(inside)
    return edges


def dependence(values):
    n = len(values)
    m = mean(values)
    z = [0.]*12+[x-m for x in values]+[0.]*12
    # Sum of squared length-13 window totals gives the triangular kernel
    # directly, including both edges of the observed sequence.
    energy = math.fsum(x*x for x in z)
    variance = math.fsum(math.fsum(z[i:i+13])**2 for i in range(n+12))/13
    radius = 1.96*math.sqrt(variance)/n
    return (n*energy/max(energy,variance) if energy else None,
            [m-radius,m+radius] if n>=26 else None)


class Scores(unittest.TestCase):
    def compare(self, actual, expected):
        if expected is None:
            self.assertIsNone(actual)
        elif isinstance(expected,list):
            self.assertEqual(len(actual),len(expected))
            for a,b in zip(actual,expected):
                self.compare(a,b)
        else:
            self.assertAlmostEqual(actual,expected,places=10)

    def panel(self, result, rows):
        ref = result["reference"]
        def losses(key):
            errors = [abs(r[key]-r["y"]) for r in rows]
            return ([v*v for v in errors],
                    [-math.log1p(-max(.000001,min(.999999,v))) for v in errors])
        base = losses(ref)
        self.assertEqual((result["n"],result["yes"]),(len(rows),sum(r["y"] for r in rows)))
        for key,score in result["scores"].items():
            brier, logs = losses(key)
            self.compare(score["brier"],mean(brier))
            self.compare(score["log"],mean(logs))
            self.compare(score["effective"],dependence(brier)[0])
            self.compare(score["drift"],mean(brier[-30:])-mean(brier[-60:-30]) if len(rows)>=60 else None)
            ps = [r[key] for r in rows]
            self.compare(score["stability"],mean(abs(ps[i]-ps[i-1]) for i in range(1,len(rows))) if len(ps)>1 else None)
            self.assertEqual(score["misses"],sum(int(p>=.5)!=r["y"] for p,r in zip(ps,rows)))
            for label,series,baseline in zip(("delta","logDelta"),(brier,logs),base):
                differences=[a-b for a,b in zip(series,baseline)]
                effective, ci = dependence(differences)
                self.compare(score[label]["ci"],ci)
                self.compare(score[label]["effective"],effective)
                self.compare(score[label]["mean"],mean(differences))
            ece = []
            self.assertEqual(sum(b["n"] for b in score["bins"]),len(rows))
            for bucket in score["bins"]:
                i = bucket["index"]
                part = [r for r in rows if i/5 <= r[key] < (i+1)/5 or (i==4 and r[key]==1)]
                total = sum(r["y"] for r in part)
                self.assertEqual(bucket["n"],len(part))
                self.compare(bucket["forecast"],mean(r[key] for r in part))
                self.compare(bucket["interval"],limits(total,len(part)))
                self.compare(bucket["observed"],total/len(part))
                ece.append(abs(math.fsum(r[key] for r in part)-total))
            self.compare(score["ece"],sum(ece)/len(rows))
            for name,months in (("Winter",(12,1,2)),("Spring",(3,4,5)),("Summer",(6,7,8)),("Fall",(9,10,11))):
                group = [b for b,r in zip(brier,rows) if int(r["day"][5:7]) in months]
                if group:
                    self.compare(score["groups"][name],[len(group),mean(group)])

    def test_frozen_development_panels(self):
        panels,_=model.inflation()
        for result in panels:
            self.panel(result,result["rows"])

    def test_clipped_endpoints_and_short_panels(self):
        for n in (1,25,26,61,365):
            rows = [dict(day=str(date(2001,1,1)+timedelta(days=i)),y=i%2,
                         a=(i%6)/5,b=(i%7+1)/10) for i in range(n)]
            self.panel(model.evaluate(rows,["a","b"],"b"),rows)

    def test_primary_screen_is_fixed_to_first_365_eligible_days(self):
        def case(i):
            actual=i%2
            values=dict(errors=.95 if actual else .05,month=.5,pooled=.45,logistic=.55,blend=.5)
            return dict(day=str(date(2000,1,1)+timedelta(days=i)),lead="afternoon",status="resolved",
                        actual=60+actual,extreme=False,conditions=[],estimates=[dict(threshold=60,probabilities=values)])
        sample=[case(i) for i in range(365)]
        self.assertNotIn("screen",model.prospective(sample[:-1],"afternoon",60))
        self.assertEqual(model.prospective(sample,"afternoon",60)["screen"],"Review required")
        self.assertNotIn("screen",model.prospective([dict(c,lead="morning") for c in sample],"morning",60))
        self.assertNotIn("screen",model.prospective([dict(c,actual=60) for c in sample],"afternoon",60))
        sample[0]["status"]="disputed"
        self.assertNotIn("screen",model.prospective(sample,"afternoon",60))
        sample[0]["status"]="resolved"
        bad=[dict(case(i),actual=61-i%2) for i in range(365,730)]
        self.assertEqual(model.prospective(bad,"afternoon",60)["screen"],"REJECTED")
        self.assertEqual(model.prospective(sample+bad,"afternoon",60)["screen"],"Review required")
