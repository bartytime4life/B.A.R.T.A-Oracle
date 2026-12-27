import unittest
import allocation as a


class AllocationTests(unittest.TestCase):
    def test_delay(self):
        self.assertEqual(list(a.months(192611,192702)),[192611,192612,192701,192702])
        series=dict.fromkeys(a.months(192607,192712),(.01,0.))
        baseline=a.signals(series)
        self.assertEqual(baseline[192712][5:],[1.,1.,1.,1.])
        series[192711]=series[192712]=(-.8,0.)
        self.assertEqual(a.signals(series)[192712],baseline[192712])
        series[192710]=(-.8,0.)
        self.assertEqual(a.signals(series)[192712][5:7],[0.,0.])

    def test_flat(self):
        flat=dict.fromkeys(a.months(192607,192712),(0.,0.))
        self.assertEqual(a.signals(flat)[192712][5:],[0.,0.,1.,.5])

    def test_cost_and_drift(self):
        r,t=a.simulate([(.1,0.),(0.,0.)],[.5,.5],0)
        self.assertAlmostEqual(r[0],.05)
        self.assertAlmostEqual(t,(.5+.55/1.05)*6)
        r,t=a.simulate([(.1,0.)],[1.],10)
        self.assertAlmostEqual(r[0],1.1*.999**2-1)
        self.assertEqual(t,24)

    def test_invalid(self):
        for w in [-.1,1.1,float('nan')]:
            with self.assertRaises(ValueError):
                a.simulate([(0.,0.)],[w],10)
        with self.assertRaisesRegex(ValueError,"Reserved"):
            a.evaluate({}, {}, {}, 2015,2016,10)
        for bad in [b'1913-01-01,1',b'1913-02-01,',b'1913-02-01,nan',b'1913-03-01,2']:
            with self.assertRaises(ValueError):
                a.parse("cpi",b"observation_date,CPIAUCNS\n1913-01-01,1\n"+bad)

    def test_recovery(self):
        row=a.metrics([-.5,0.,1.,-.1],0.,[1.]*4,1.)
        self.assertEqual(row["underwater"],2)
        self.assertEqual(row["drawdown"],-.5)
        self.assertAlmostEqual(row["real"],row["cagr"])
        self.assertEqual(a.bootstrap([.01,-.01]*12,[.01,-.01]*12),[0.,0.])

    def test_public_summary(self):
        d=a.release()
        self.assertFalse(d["tradeEligible"])
        self.assertEqual(d["state"],"ABSTAIN")
        self.assertEqual(d["gates"],dict(economic=True,interval=False,drawdown=True,eras=False))
        self.assertEqual(a.digest((a.ROOT/"docs/ALLOCATION-PROTOCOL.md").read_bytes().replace(b"\r\n",b"\n")),a.PROTOCOL)
        self.assertEqual(len(d["runs"]),16)
        for k,v in d["sources"].items():
            self.assertEqual(set(v),{"url","sha256","start","end","count","missing"})
            self.assertEqual(v["sha256"],a.HASHES[k])
        for rows in d["runs"].values():
            self.assertEqual(set(rows),set(a.RULES))
            for name in a.RULES[5:]:
                row=rows[name]
                self.assertEqual(row["matched"]["exposure"],row["exposure"])
                self.assertAlmostEqual(row["edge"],row["cagr"]-row["matched"]["cagr"])
                if row.get("risk"):
                    self.assertAlmostEqual(row["volatility"],row["risk"]["volatility"],places=6)
