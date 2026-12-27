from copy import deepcopy
import unittest
from unittest.mock import patch

import preservation as p


class CapitalReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=p.release()

    def test_independent_arithmetic(self):
        # Independent ratios from the six SEC wealth tables.
        hold=[.83/40.66,66/55,42/30,285/325,152.66/177,263.01/578.37]
        for b in (0,10,25,50,100):
            net=[x*(10000-b)/(10000+b) for x in hold]
            cash=self.data['tests']['cash'][str(b)]
            dual=self.data['tests']['dual'][str(b)]
            self.assertAlmostEqual(cash['hold'],sum(net)/6-1)
            self.assertAlmostEqual(cash['screen'],(net[0]+4+net[-1])/6-1)
            self.assertAlmostEqual(dual['difference'],(1-net[2])/6)
            for t in (cash,dual):
                self.assertLessEqual(t["rounding"][0],t["difference"])
                self.assertLessEqual(t["difference"],t["rounding"][1])
                self.assertLess(t["rounding"][1],0)
            self.assertLess(cash['difference'],0)
            self.assertEqual(next(x for x in dual['details'] if x['symbol']=='JBLU')['without'],0)

    def test_scope(self):
        d=self.data
        self.assertFalse(d['tradeEligible'])
        self.assertEqual(d['verdict'],'ABSTAIN')
        self.assertEqual(len(d['failures']),6)
        self.assertTrue(all(x['report']['filed']<x['day']<=x['event']['filed'] for x in d['failures']))
        self.assertEqual(len(d['recoveries']),4)
        self.assertEqual(sum('excluded' in r for r in d['rows']),5)
        self.assertFalse({x['symbol'] for x in d['rows']} & {x['symbol'] for x in d['failures']+d['recoveries']})
        self.assertEqual(len(set(x['accession'] for x in d['review'])),148)
        self.assertEqual(sum(len(r['exhibits']) for r in d['review']),226)

    def test_block_invalid(self):
        rows=deepcopy(self.data['rows'])
        for cost in (-1,1001,True,2.5):
            with self.assertRaises(ValueError):
                p.compare(rows,'cash',cost)
        x=next(r for r in rows if 'start' in r)
        for field,value in [('cash',None),('start','0'),('end','-1')]:
            with patch.dict(x,{field:value}),self.assertRaises(ValueError):
                p.compare(rows,'cash',0)
        with patch.object(p,'PIN','changed'),self.assertRaises(ValueError):
            p.release()

    def test_no_silent_clearance(self):
        x=p.surveillance.release()['records'][0]
        row=dict(accession=x['accession'],primaryUrl=x['url'],form=x['form'],
                 filingDate=x['day'],acceptedRaw=x['accepted'])
        r=dict(asOf="2026-12-27",symbol=x['symbol'],pending=[row],alerts=["Unreviewed SEC filings"])
        self.assertTrue(p.reconcile(dict(r,asOf='2026-12-26'))['pending'])
        for field in row:
            self.assertTrue(p.reconcile(dict(r,pending=[dict(row,**{field:'changed'})]))['pending'])
        self.assertFalse(p.reconcile(r)['pending'])
        self.assertEqual(r['state'],'ABSTAIN')
