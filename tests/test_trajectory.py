import unittest
import trajectory as t


class TrajectoryTest(unittest.TestCase):
    def test_release(self):
        d=t.release()
        self.assertEqual(d["state"],"ABSTAIN")
        self.assertFalse(d["tradeEligible"])
        self.assertEqual(len({x["cik"] for x in d["examples"]}),159)
        self.assertEqual(len(d["controls"]),250)
        self.assertEqual(sum("finding" in s for s in d["controls"]),2)
        self.assertTrue(all(r["accepted"]<"2016" for s in d["examples"] for r in s["points"]))
        self.assertEqual(d["stats"]["groups"]["train"]["complete"],65)
        self.assertEqual(sum(v["state"]=="SCOPE_TIE" for v in d["issues"]),1)

    def test_no_leakage(self):
        a=dict(accepted="2014-05-01",period="2014-03-31",fy="2014",fp="Q1")
        b=dict(accepted="2014-02-01",period="2013-12-31",fy="2013",fp="FY")
        def look(h):
            return t.window_match(h,a,"FY",2013,(77,105),True)
        self.assertEqual(look([b]),b)
        for other in [[b,b],[dict(b,accepted=a["accepted"])],[dict(b,fy="2012")],[dict(b,period="2014-03-01")]]:
            self.assertIsNone(look(other))

    def test_differences(self):
        def point(v):
            return dict(working=v,assets=100,cash=v,cfo=-v,operating=-10)
        v=t.features([point(2),point(6),point(9)],point(4))
        self.assertEqual(v,[.09,.09,-.09,.03,.03,-.01,-.01,-.05,-.1])
        self.assertIsNone(t.features([None,point(6),point(9)],None)[5])
        self.assertIsNone(t.ratio(5,-1))

    def test_metric(self):
        s=t.score([dict(y=i,p={"a":.5}) for i in [0,1]],"a")
        self.assertEqual(s["auc"],.5)
        self.assertEqual(s["brier"],.25)
        self.assertIsNone(s["mcc"])
        self.assertIsNone(t.score([],"a"))

    def test_training(self):
        pop=[dict(y=i%2,values=[i%2],train=True) for i in range(10)]
        m=t.fit(pop,1)
        self.assertGreater(t.predict(m,[1]),t.predict(m,[0]))
        pop[0]["train"]=False
        with self.assertRaises(ValueError):
            t.fit(pop,1)

    def test_q3_and_precision(self):
        a=dict(cik=1,fy="2014",yearEnd="--12-31",accepted="20140801",end="2014-06-30",fp="Q2",
               facts={"cfo":[["2014-01-01",-40,"0","q2","t"]]})
        b=dict(a,accepted="20141101",end="2014-09-30",fp="Q3",
               facts={"cfo":[["2014-01-01",-60,"0","ytd","t"],["2014-07-01",-21,"0","q3","t"]]})
        r=dict(cik=1,fp="Q3",prior=-40,ytd=-60,direct=-21)
        self.assertEqual(t.compare(a,b,r)["status"],"within")
        b["facts"]["cfo"][1][4]="changed"
        with self.assertRaisesRegex(ValueError,"namespace"):
            t.compare(a,b,r)
