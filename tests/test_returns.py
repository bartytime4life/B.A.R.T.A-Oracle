import unittest
from fractions import Fraction

import return_study as r


class Returns(unittest.TestCase):
    def test_pinned(self):
        data=r.release()
        self.assertEqual(data["verdict"],"REJECT")
        self.assertFalse(data["tradeEligible"])
        self.assertEqual(len(data["sources"]),39)
        out=data["test"]
        self.assertEqual((out["wins"],out["paths"],out["atLeast"]),(4,4096,2263))
        self.assertTrue(all(s["active"]["wealth"]<s["equal"]["wealth"] for s in out["scores"]))

    def test_independent_execution(self):
        test=r.release()["test"]
        rows=test["observations"]
        for score in test["scores"]:
            cost=Fraction(score["bps"],10000)
            side=(1-cost)/(1+cost)
            # Exact rational full switches and closed form 50/50 rebalance
            rule=side
            wealth=side
            last=None
            for row in rows:
                def factor(symbol):
                    x,y=row["inputs"][symbol]["stock"]
                    return Fraction(y,x)
                pick=max(row["signals"],key=row["signals"].get)
                self.assertEqual(row["pick"],pick)
                if last and pick!=last:
                    rule*=side
                rule*=factor(pick)
                last=pick
                a,b=factor("CAT"),factor("PCAR")
                wealth*=((a+b)-cost*abs(a-b)*(row!=rows[-1]))/2
            self.assertAlmostEqual(float(rule),score["active"]["wealth"],places=11)
            self.assertAlmostEqual(float(wealth),score["equal"]["wealth"],places=11)

    def test_hold_costs_and_rebalance(self):
        rows=[dict(factors={"CAT":1,"PCAR":1})]*4
        side=.999/1.001
        self.assertAlmostEqual(r.portfolio(rows,[1]*4,10)["wealth"],side)
        self.assertAlmostEqual(r.portfolio(rows,[0,1,0,1],10)["wealth"],side**4)
        for w,cost in [([1],0),([2]*4,1),([1]*4,-5)]:
            with self.assertRaises(ValueError):
                r.portfolio(rows,w,cost)

    def test_index_and_information_clock(self):
        data=r.credit.release()
        for row in r.release()["test"]["observations"]:
            for symbol in r.SYMBOLS:
                obs=row["inputs"][symbol]
                self.assertLess(obs["known"],str(row["year"]-1)+"-12-01")
                source=data["issuers"][symbol]["history"][row["year"]-2013]
                self.assertEqual(obs["known"],source["known"])
                self.assertAlmostEqual(source["financing"]/source["prior"]["financing"]-1,row["signals"][symbol])
        with self.assertRaises(ValueError):
            r.levels("CAT",2024,b"Stock price only")
        with self.assertRaises(ValueError):
            r.trial(r.release()["test"]["observations"][1:])

    def test_bankruptcy_is_not_terminal_recovery(self):
        failures=r.release()["failed"]
        self.assertEqual(set(failures),{"htz","yrc"})
        for f in failures.values():
            self.assertIsNone(f["recovery"])
            self.assertFalse(f["pooled"])
            self.assertLess(f["petition"],f["accepted"])
            for item in f["cases"]:
                self.assertLess(item["known"],item["entry"]["day"])
                self.assertLess(item["entry"]["day"],item["exit"]["day"])
        self.assertIsNone(failures["yrc"]["cases"][0]["prior"])
        self.assertAlmostEqual(failures["htz"]["cases"][-1]["priceNet"],128/1575*.999/1.001-1)
        with self.assertRaises(ValueError):
            r.mark("htz","2020-12-31",b"estimated price $1.28")

    def test_quarantine_and_dedup(self):
        data=r.release()["schedules"]
        self.assertEqual(sum(len(s["records"]) for s in data.values()),126)
        self.assertEqual(len(set().union(*(s["counts"] for s in data.values()))),9)
        self.assertEqual(data["yrc"]["hold"][0]["number"],"20135162830")
        for s in data.values():
            self.assertEqual(len({(v["state"],v["number"]) for v in s["records"]}),len(s["records"]))
            self.assertTrue(all(v["day"]<=s["accepted"][:10] for v in s["records"]))
        raw=b"<tr><td>Secretary of State, Kansas</td><td>UCC 03/12/2011</td><td>1212 01/01/2010</td><td>private</td><td>private</td><td>private</td></tr>"
        sample=r.schedule("yrc",raw*2,"2014-01-01")
        self.assertEqual(sample["counts"],{"KS":1})
        self.assertNotIn("private",str(sample))
