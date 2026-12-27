import unittest
from copy import deepcopy
import reconstruct as r


def pair():
    a=dict(cik=1,end="2013-03-31",accepted="20130510120000",fy="2013",fp="Q1",yearEnd="--12-31",
           facts={"cfo":[["2013-01-01",-100,"0","one","namespace"]]})
    b=deepcopy(a)
    b.update(end="2013-06-30",accepted="20130810120000",fp="Q2")
    b["facts"]["cfo"][0][1]=250
    return a,b


def run_pair(a,b):
    return r.reconcile(a,b,dict(cfo=-100,ytd=250),dict(nextCfo=None))


class ReconstructionTests(unittest.TestCase):
    def test_release(self):
        d=r.release()
        self.assertEqual(sum(d["counts"].values()),375)
        self.assertEqual(d["studies"]["E"],d["studies"]["F"])
        self.assertEqual(len(d["rows"]),443)
        self.assertEqual(len(d["reviews"]),59)
        self.assertEqual(len(d["flags"]),124)
        self.assertFalse(d["tradeEligible"])
        self.assertEqual(len({x["cik"] for x in d["rows"]}),443)

    def test_negative(self):
        v=run_pair(*pair())
        self.assertEqual(v["status"],r.PROVISIONAL)
        self.assertEqual(v["cfo"]["value"],350)
        self.assertEqual(v["cfo"]["start"],"2013-04-01")

    def test_period(self):
        a,b=pair()
        for k,v in (("fp","Q3"),("accepted","20160101"),("accepted",a["accepted"]),("cik",2),
                    ("yearEnd","--11-30"),("fy","2014"),("end","2013-08-31")):
            self.assertEqual(run_pair(a,dict(b,**{k:v}))["status"],r.CONFLICT)
        b["facts"]["cfo"][0][0]="2013-01-02"
        self.assertEqual(run_pair(a,b)["status"],r.CONFLICT)

    def test_untrusted(self):
        a,b=pair()
        self.assertEqual(run_pair(a,{"error":"missing"})["status"],r.MISSING)
        b["facts"]["cfo"].append(["2013-01-01",5,"0","other","namespace"])
        self.assertEqual(run_pair(a,b)["status"],r.CONFLICT)
        b["facts"]["cfo"].pop()
        b["facts"]["cfo"][0][4]="different"
        self.assertEqual(run_pair(a,b)["status"],r.CONFLICT)
        self.assertNotIn("EarningsPerShareBasic",r.FLOWS)
        self.assertNotIn("Assets",r.FLOWS)

    def test_precision(self):
        a,b=pair()
        b["facts"]["cfo"][0][2]="-3"
        self.assertEqual(run_pair(a,b)["status"],"REJECTED")
        b["facts"]["cfo"][0][2]="0"
        b["facts"]["cfo"].append(["2013-04-01",351,"0","q2","namespace"])
        self.assertTrue(run_pair(a,b)["cfo"]["agrees"])
        b["facts"]["cfo"][-1][1]=-350
        self.assertEqual(run_pair(a,b)["status"],r.CONFLICT)

    def test_no_observations(self):
        result=r.evaluate([],"F")
        self.assertIsNone(result["mcc"])
        self.assertIsNone(result["balanced"])

    def test_parser(self):
        raw=b"""ACCESSION NUMBER: a
CONFORMED SUBMISSION TYPE: 10-Q
<ACCEPTANCE-DATETIME>20130601120000
CONFORMED PERIOD OF REPORT: 20130331
<TYPE>EX-101.INS<XBRL>
<xbrl xmlns="http://www.xbrl.org/2003/instance" xmlns:d="http://xbrl.sec.gov/dei/2013" xmlns:g="http://fasb.org/us-gaap/2013-01-31" xmlns:i="http://www.xbrl.org/2003/iso4217">
<context id="a"><entity><identifier scheme="http://www.sec.gov/CIK">001</identifier></entity><period><startDate>2013-01-01</startDate><endDate>2013-03-31</endDate></period></context>
<unit id="u"><measure>i:USD</measure></unit>
<d:DocumentType contextRef="a">10-Q</d:DocumentType><d:DocumentPeriodEndDate contextRef="a">2013-03-31</d:DocumentPeriodEndDate>
<d:AmendmentFlag contextRef="a">false</d:AmendmentFlag>
<g:Revenues unitRef="u" contextRef="a" decimals="0">20</g:Revenues></xbrl></XBRL>"""
        def parse(b):
            return r.read_instance(b,"a",1,"10-Q")["facts"]
        self.assertEqual(parse(raw)["revenue"][0][1],20)
        self.assertFalse(parse(raw.replace(b"i:USD",b"i:EUR")))
        for old,new in [(b"false",b"true"),(b"20130601",b"20160601"),(b"</entity>",b"<segment/></entity>")]:
            with self.assertRaises(ValueError):
                parse(raw.replace(old,new))

    def test_sql_context_joins(self):
        a,b=pair()
        a["facts"]["cfo"][0][3]="priorContext"
        b["facts"]["cfo"][0][3]="laterContext"
        detail={"calc":run_pair(a,b)["cfo"]}
        with r.closing(r.sqlite3.connect(":memory:")) as db:
            db.executescript("create table original_instance(accession,doc); create table reconstruction_review(accession,follow,detail);")
            db.executemany("insert into original_instance values(?,?)",[("a",r.canonical(a)),("b",r.canonical(b))])
            db.execute("insert into reconstruction_review values('a','b',?)",(r.canonical(detail),))
            r.check_math(db,{"rows":[detail]})
            db.execute("update reconstruction_review set detail=json_set(detail,'$.calc.value',999)")
            with self.assertRaisesRegex(ValueError,"SQL replication"):
                r.check_math(db,{"rows":[detail]})
