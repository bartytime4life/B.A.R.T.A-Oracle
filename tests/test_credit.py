from datetime import date
from fractions import Fraction
import unittest

import credit_study as c


class SourceChecks(unittest.TestCase):
    def test_no_fuzzy_parent_inference(self):
        self.assertEqual(c.identify("PACCAR FINANCIAL CORP."),"PACCAR Financial Corp")
        for x in ("Deere Credit", "PACCAR Financial Corp / Agent", "Caterpillar Financial", None,
                  "CATERPILLAR FINANCIAL SERVICES CORPORAITON","Deere Credit, Inc. and/or Other"):
            self.assertIsNone(c.identify(x))
        self.assertFalse(c.verified_owner(b"wholly owned subsidiary of Another Inc","PACCAR"))
        for k,v in c.PORTALS.items():
            with self.assertRaises(ValueError):
                c.verify_rights(k,dict(id=v[1],licenseId="unknown"))

    def test_initial_scope_and_dedup(self):
        r=dict(lien_type="UCC",file_type="INITIAL",party_type="SP",entity_type="ORG",
               original_file_number="1",file_number="1",filing_date="2025-01-01",entity="Deere Credit, Inc.")
        rows=[r,r,dict(r,file_type="AMENDMENT",entity="PACCAR Financial Corp"),
              dict(r,party_type="DB",entity="Private borrower"),dict(r,entity_type="IND",entity="Private individual")]
        sample=c.state_sample("or",rows,date(2025,2,1))
        self.assertEqual((sample["initial"],sample["linked"],sum(sample["counts"].values())),(1,1,1))
        self.assertNotIn("Private",str(sample))
        with self.assertRaises(ValueError):
            c.state_sample("or",rows,date(2024,12,31))
        with self.assertRaises(ValueError):
            c.state_sample("or",[r,dict(r,filing_date="2025-01-02")],date(2025,3,1))

    def test_ct_and_co_scope(self):
        a=dict(cd_flng_type="ORIG FIN STMT",tx_lien_descript="OFS",id_lien_flng_nbr="1",
               id_ucc_flng_nbr="1",dt_accept="2024-01-01",sec_party_nm_bus="Deere Credit, Inc.")
        self.assertEqual(c.state_sample("ct",[a,dict(a,tx_lien_descript="IRS",id_lien_flng_nbr="2",
                         id_ucc_flng_nbr="2")],date(2025,1,1))["initial"],1)
        r=dict(fileid="1",actiontypecode="A",recordstatus="active",assignor="0",organizationname="Deere Credit, Inc.")
        f=dict(fileid="1",filingdate="2024-01-01",filingtype="ucc",transactiontype="Initial Filing",
               documenttype="UCC financing statement",terminationflag=False,continuation=False,
               transactionid="5",masterdocumentid="5")
        for filings,party in [([f,f],r),([f],dict(r,assignor="1"))]:
            with self.assertRaises(ValueError):
                c.state_sample("co",[party],date(2025,1,1),filings)

    def test_frozen_samples(self):
        data=c.release()
        self.assertFalse(data["tradeEligible"])
        self.assertEqual([data["states"][k]["linked"] for k in ("co","ct","or")],[22,320,60])
        self.assertEqual(len(data["sources"]),51)
        self.assertEqual(len(data["links"]),4)
        for link in data["links"]:
            self.assertIn(link["accession"].replace("-",""),link["url"])


class ForecastChecks(unittest.TestCase):
    def test_full_replay(self):
        for company in c.release()["issuers"].values():
            for metric in ("revenue","earnings"):
                actual=c.evaluate(company["history"],metric)
                self.assertEqual(actual,company[metric])
                self.assertEqual([r["target"] for r in actual["tests"]],list(range(2019,2026)))
                for r in actual["tests"]:
                    self.assertLess(int(r["origin"][:4]),r["target"])
                    self.assertLessEqual(r["knownThrough"],r["target"]-2)

    def test_no_future_information(self):
        rows=c.release()["issuers"]["CAT"]["history"]
        self.assertEqual(rows[0]["financing"],49126000000)
        self.assertEqual(rows[1]["prior"]["financing"],17058000000)
        for metric in ("earnings","revenue"):
            expected=c.evaluate(rows,metric)["tests"][0]
            for r in rows[7:]:
                r["financing"]*=2
                r[metric]*=3
            check=c.evaluate(rows,metric)["tests"][0]
            self.assertEqual(check["financing"],expected["financing"])
            self.assertNotEqual(check["actual"],expected["actual"])
        with self.assertRaises(ValueError):
            c.evaluate(rows[:2]+rows[3:],"revenue")

    def test_independent_exact_linear_fit(self):
        # Re-estimate with rational raw sums instead of centered floating-point values.
        for entry in c.release()["issuers"].values():
            rows=entry["history"]
            x=[100*(Fraction(r["financing"],r["prior"]["financing"])-1) for r in rows[1:]]
            for metric in ("revenue","earnings"):
                y=[100*Fraction(r[metric]-r["prior"][metric],r["prior"]["revenue"]) for r in rows[3:]]
                for v in entry[metric]["tests"]:
                    n=v["target"]-2015
                    a,b=x[:n],y[:n]
                    slope=(n*sum(i*j for i,j in zip(a,b))-sum(a)*sum(b))/(n*sum(i*i for i in a)-sum(a)**2)
                    expected=(sum(b)-slope*sum(a))/n+slope*x[n+1]
                    self.assertAlmostEqual(float(expected),v["financing"],places=9)
