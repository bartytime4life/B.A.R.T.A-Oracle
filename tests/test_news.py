"""Invented filings, people and companies only. No test contacts a provider."""
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

import filings
import key_store
import news
import oracle
import sec_contact

LINUX = sys.platform == "linux"
CONTACT = "Marker Project research@example.invalid"
CIK, OTHER, FUND = "0000000101", "0000000202", "0000000303"
NOW = datetime(2030, 3, 1, 15, tzinfo=timezone.utc)
TICKER_FILE = {"0": {"cik_str": 101, "ticker": "DEMO", "title": "Demo Widgets"},
               "1": {"cik_str": 202, "ticker": "OTH-B", "title": "Other <b>Co</b>"},
               "2": {"cik_str": 101, "ticker": "DEMOA", "title": "Demo Widgets"},
               "3": {"cik_str": 1, "ticker": "TWO", "title": "One"}, "4": {"cik_str": 2, "ticker": "TWO", "title": "Two"}}


def accession(n):
    return f"0000000101-30-{n:06d}"


def submissions(rows, cik=CIK, tickers=("DEMO",), name="Demo Widgets"):
    keys = ("form", "accessionNumber", "filingDate", "reportDate", "acceptanceDateTime", "primaryDocument", "items")
    return json.dumps({"cik": cik, "name": name, "tickers": list(tickers),
                       "filings": {"recent": {k: [row[i] for row in rows] for i, k in enumerate(keys)}}}).encode()


def row(form, n, filed="2030-02-20", period="2030-02-18", document="form.xml", items="", hour=12):
    return form, accession(n), filed, period, f"{filed}T{hour:02d}:00:00.000Z", document, items


def value(name, text):
    return f"<{name}><value>{text}</value></{name}>"


def trade(code, direction, shares="100", price="2.50", derivative=False, date="2030-02-18"):
    kind = "derivative" if derivative else "nonDerivative"
    paid = value("transactionPricePerShare", price) if price else '<transactionPricePerShare><footnoteId id="F1"/></transactionPricePerShare>'
    return (f"<{kind}Transaction>{value('securityTitle', 'Common')}{value('transactionDate', date)}"
            f"<transactionCoding><transactionFormType>4</transactionFormType><transactionCode>{code}</transactionCode></transactionCoding>"
            f"<transactionAmounts>{value('transactionShares', shares)}{paid}"
            f"{value('transactionAcquiredDisposedCode', direction)}</transactionAmounts>"
            f"<ownershipNature>{value('directOrIndirectOwnership', 'D')}</ownershipNature></{kind}Transaction>")


def form4(*trades, options="", owners=("Example Person",), plan="<aff10b5One>0</aff10b5One>", original="",
          issuer="101", head=""):
    people = "".join(
        f"<reportingOwner><reportingOwnerId><rptOwnerCik>9</rptOwnerCik><rptOwnerName>{name}</rptOwnerName></reportingOwnerId>"
        "<reportingOwnerRelationship><isDirector>1</isDirector><isOfficer>true</isOfficer>"
        "<officerTitle>Chief Example</officerTitle></reportingOwnerRelationship></reportingOwner>" for name in owners)
    return (f'<?xml version="1.0"?>{head}<ownershipDocument><documentType>4</documentType>{original}'
            f"<issuer><issuerCik>{issuer}</issuerCik><issuerName>Demo</issuerName></issuer>{people}{plan}"
            f"<nonDerivativeTable>{''.join(trades)}</nonDerivativeTable>"
            f"<derivativeTable>{options}</derivativeTable></ownershipDocument>").encode()


def report(rows, period="12-31-2029", amendment="", total=None, form="13F-HR"):
    extra = (f"<isAmendment>true</isAmendment><amendmentInfo><amendmentType>{amendment}</amendmentType></amendmentInfo>"
             if amendment else "<isAmendment>false</isAmendment>")
    table = "".join(
        f"<n1:infoTable><n1:nameOfIssuer>{name}</n1:nameOfIssuer><n1:titleOfClass>COM</n1:titleOfClass><n1:cusip>{cusip}</n1:cusip>"
        f"<n1:value>{worth}</n1:value><n1:shrsOrPrnAmt><n1:sshPrnamt>{shares}</n1:sshPrnamt><n1:sshPrnamtType>SH</n1:sshPrnamtType>"
        f"</n1:shrsOrPrnAmt>{f'<n1:putCall>{option}</n1:putCall>' if option else ''}</n1:infoTable>"
        for name, cusip, worth, shares, option in rows)
    return (f"<SEC-DOCUMENT>\n<DOCUMENT>\n<TYPE>{form}\n<TEXT>\n<XML>\n<?xml version=\"1.0\" encoding=\"UTF-8\"?>"
            f'<edgarSubmission xmlns="urn:cover"><headerData><submissionType>{form}</submissionType></headerData><formData>'
            f"<coverPage><reportCalendarOrQuarter>{period}</reportCalendarOrQuarter>{extra}</coverPage>"
            f"<summaryPage><tableEntryTotal>{len(rows) if total is None else total}</tableEntryTotal></summaryPage>"
            f"</formData></edgarSubmission>\n</XML>\n</TEXT>\n</DOCUMENT>\n<DOCUMENT>\n<TYPE>INFORMATION TABLE\n<TEXT>\n<XML>\n"
            f'<n1:informationTable xmlns:n1="urn:table">{table}</n1:informationTable>\n</XML>\n</TEXT>\n</DOCUMENT>\n').encode()


def feed(link="https://www.federalreserve.gov/newsevents/pressreleases/a.htm", heading="Statement"):
    return (f"<rss version='2.0'><channel><item><title><![CDATA[{heading}]]></title><link><![CDATA[{link}]]></link>"
            f"<pubDate>Wed, 27 Feb 2030 19:00:00 GMT</pubDate></item></channel></rss>").encode()


class ParserTests(unittest.TestCase):
    def test_trades_are_never_mixed(self):
        found = news.ownership(form4(
            trade("P", "A"), trade("S", "D", price="3"), trade("A", "A", price="0"), trade("F", "D"), trade("G", "D", price=""),
            options=trade("M", "D", derivative=True) + trade("P", "A", derivative=True)), CIK)
        self.assertEqual([t["code"] for t in found["purchases"]], ["P"])
        self.assertEqual([t["code"] for t in found["sales"]], ["S"])
        self.assertEqual([t["code"] for t in found["other"]], ["A", "F", "G", "M", "P"])
        self.assertTrue(found["other"][-1]["derivative"])
        self.assertIsNone(found["other"][2]["price"])  # Stated in a footnote, not zero
        self.assertEqual(found["other"][0]["price"], "0")
        self.assertEqual(found["owners"][0]["roles"], ["Director", "Chief Example"])

    def test_plan_mark_owners_and_other_issuers(self):
        for mark, expected in (("<aff10b5One>1</aff10b5One>", True), ("<aff10b5One>false</aff10b5One>", False), ("", None)):
            self.assertIs(news.ownership(form4(trade("S", "D"), plan=mark), CIK)["plan"], expected)
        self.assertEqual(len(news.ownership(form4(trade("P", "A"), owners=("One", "Two")), CIK)["owners"]), 2)
        self.assertFalse(news.ownership(form4(trade("P", "A")), CIK)["otherIssuer"])
        self.assertTrue(news.ownership(form4(trade("P", "A"), issuer="202"), CIK)["otherIssuer"])

    def test_long_insider_reports_are_refused_not_cut(self):
        full = [trade("S", "D")] * news.MAX_TRADES
        self.assertEqual(len(news.ownership(form4(*full), CIK)["sales"]), news.MAX_TRADES)
        with self.assertRaisesRegex(news.Unavailable, "too long"):
            news.ownership(form4(*full, trade("S", "D")), CIK)

    def test_hostile_or_malformed_xml_is_refused(self):
        good = form4(trade("P", "A"))
        for bad in (form4(trade("P", "A"), head='<!DOCTYPE x [<!ENTITY a "b">]>'), b"", b"<html></html>", b"\xff\xfe<\x00",
                    good.replace(b"<value>100<", b"<value>-100<"), good.replace(b"<value>100<", b"<value>1e9<"),
                    good.replace(b"<value>A<", b"<value>X<"), good[:-20], good + b" " * news.FORM4_BYTES,
                    '<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE x><x/>'.encode("utf-16")):
            with self.subTest(bad=bad[:40]), self.assertRaises(news.Unavailable):
                news.ownership(bad, CIK)

    def test_holdings_units_duplicates_and_totals(self):
        rows = [("Demo", "000000001", "10", "5", ""), ("Demo", "000000001", "20", "10", ""), ("Demo", "000000001", "7", "3", "Put")]
        old = news.holdings(report(rows), "2023-01-02")["rows"]
        new = news.holdings(report(rows), "2023-01-03")
        key = ("000000001", "SH", "")
        self.assertEqual((old[key]["value"], new["rows"][key]["value"]), (30000, 30))
        self.assertEqual(new["rows"][key]["shares"], 15)
        self.assertEqual(new["rows"][("000000001", "SH", "Put")]["shares"], 3)
        self.assertTrue(new["complete"])
        self.assertFalse(news.holdings(report(rows, total=4), "2030-02-01")["complete"])
        cheap = [("Demo", f"00000000{n}", "2", "100", "") for n in range(5)]
        self.assertTrue(news.holdings(report(cheap), "2030-02-01")["unitsDoubtful"])
        with self.assertRaises(news.Unavailable):
            news.holdings(report(rows, amendment="SURPRISE", form="13F-HR/A"), "2030-02-01")
        with self.assertRaises(news.Unavailable):
            news.holdings(report(rows).replace(b"<XML>\n<?xml", b"<XML>\n<!DOCTYPE a><?xml"), "2030-02-01")

    def test_feed_accepts_only_official_links(self):
        self.assertEqual(news.announcements(feed(heading="Tom &amp; <b>x</b>"))[0]["title"], "Tom & <b>x</b>")
        for link in ("http://www.federalreserve.gov/a", "https://www.federalreserve.gov.example.invalid/", "javascript:alert(1)",
                     "https://www.federalreserve.gov/a b", ""):
            with self.subTest(link=link), self.assertRaises(news.Unavailable):
                news.announcements(feed(link))
        with self.assertRaises(news.Unavailable):
            news.announcements(b"<!DOCTYPE rss>" + feed())

    def test_press_headlines_are_whole_and_link_to_their_publisher(self):
        story, long = news.PRESS_LINK + "2030/03/01/x/", "x" * 500
        self.assertEqual(news.announcements(feed(story, heading=long), news.PRESS_LINK)[0]["title"], long)
        for link, heading in ((story, long + "x"), ("https://www.federalreserve.gov/a", "x"),
                              ("https://techcrunch.com.example.invalid/", "x")):
            with self.subTest(link=link), self.assertRaises(news.Unavailable):
                news.announcements(feed(link, heading=heading), news.PRESS_LINK)


class DeskCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.replies, self.calls = {}, []
        for change in (patch.dict(os.environ, {filings.AGENT: CONTACT}), patch("news._now", return_value=NOW),
                       patch("news.time.sleep")):
            change.start()
            self.addCleanup(change.stop)
        opener = patch("filings.request.build_opener")
        self.opener = opener.start()
        self.addCleanup(opener.stop)
        self.opener.return_value.open.side_effect = self.answer
        self.desk = news.NewsDesk(self.home)
        self.replies[news.TICKERS] = json.dumps(TICKER_FILE).encode()

    def answer(self, req, timeout):
        self.assertEqual((req.get_method(), req.data), ("GET", None))
        self.assertEqual(req.headers["User-agent"], "BARTA-Oracle/1.0" if req.full_url in (news.FED, news.PRESS) else CONTACT)
        self.calls.append(req.full_url)
        reply = self.replies[req.full_url]
        if isinstance(reply, Exception):
            raise reply
        response = MagicMock(status=200)
        response.geturl.return_value = req.full_url
        response.read.side_effect = io.BytesIO(reply).read
        response.__enter__.return_value = response
        return response

    def add(self, ticker="DEMO"):
        return self.desk.dispatch("newsAddCompany", {"ticker": ticker, "optIn": True})

    def company(self, cik=CIK):
        return self.desk.dispatch("newsCompany", {"cik": cik, "optIn": True})

    def url(self, n, name="form.xml"):
        return f"{filings.ARCHIVE}101/{accession(n).replace('-', '')}/{name}"


class DeskTests(DeskCase):
    def test_nothing_is_requested_without_an_explicit_action(self):
        self.assertEqual(self.desk.dispatch("news", {})["companies"], [])
        for action, payload in (("news", {"optIn": True}), ("newsCompany", {"cik": CIK}), ("newsFed", {}),
                                ("newsFed", {"optIn": 1}), ("newsCompany", {"cik": 101, "optIn": True}),
                                ("newsCompany", {"cik": CIK, "optIn": True}),
                                ("newsAddCompany", {"ticker": "DEMO", "optIn": True, "url": "https://example.invalid"}),
                                ("newsAddCompany", {"ticker": "../x", "optIn": True}),
                                ("newsRemove", {"list": "events", "cik": CIK})):
            with self.subTest(action=action, payload=payload), self.assertRaises(ValueError):
                self.desk.dispatch(action, payload)
        self.assertEqual(self.calls, [])

    def test_watchlist_matches_ids_and_stays_private(self):
        self.assertEqual(self.add("demo")["companies"], [{"cik": CIK, "name": "Demo Widgets", "ticker": "DEMO"}])
        self.assertEqual(self.add("oth.b")["companies"][1]["ticker"], "OTH-B")
        self.assertEqual(self.calls, [news.TICKERS])  # Reused within the session
        for ticker, message in (("NOPE", "no match"), ("TWO", "more than one"), ("DEMOA", "already"), ("", "Enter")):
            with self.subTest(ticker=ticker), self.assertRaisesRegex(ValueError, message):
                self.add(ticker)
        path = self.home / news.FILE
        if LINUX:
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual([p.name for p in self.home.iterdir()], [news.FILE])
        self.desk.dispatch("newsRemove", {"list": "companies", "cik": CIK})
        self.assertEqual(len(news.NewsDesk(self.home).dispatch("news", {})["companies"]), 1)

    def find(self, text):
        return self.desk.dispatch("newsFind", {"text": text, "optIn": True})

    def test_a_company_is_found_by_name(self):
        rows = [("BIG", 1, "Big Walrus Inc."), ("WAL", 2, "Walrus Foods Corp"), ("WALR", 2, "Walrus Foods Corp"), ("FORD", 3, "Forward Widgets"), ("F", 4, "FORD MOTOR CO"), ("DUP", 5, "Walrus One"), ("DUP", 6, "Walrus Two")]
        self.replies[news.TICKERS] = json.dumps({str(i): {"cik_str": c, "ticker": t, "title": n} for i, (t, c, n) in enumerate(rows)}).encode()
        names = lambda text: [m["name"] for m in self.find(text)["matches"]]
        self.assertEqual(names("walrus"), ["Walrus Foods Corp", "Big Walrus Inc."])  # Names that begin with it come first.
        self.assertEqual(names("ford"), ["Forward Widgets", "FORD MOTOR CO"])        # A ticker and another company's name: the owner picks.
        self.assertEqual(names("ford mot"), ["FORD MOTOR CO"])
        self.assertEqual(names("foods walrus"), [])
        self.assertEqual(self.calls, [news.TICKERS])
        with patch.object(news, "MOST_FOUND", 1):
            self.assertTrue(self.find("walrus")["more"])
        for bad in ("", "  ", "!", "x" * 101):
            with self.assertRaises(ValueError):
                self.find(bad)

    def test_a_removal_can_be_undone_without_asking_the_sec(self):
        self.add()
        before = self.add("OTH-B")["companies"]
        self.assertEqual(len(self.desk.dispatch("newsRemove", {"list": "companies", "cik": CIK})["companies"]), 1)
        self.assertEqual(self.desk.dispatch("newsUndo", {})["companies"], before)  # At its old place
        self.assertEqual(self.calls, [news.TICKERS])
        with self.assertRaisesRegex(ValueError, "nothing to bring back"):
            self.desk.dispatch("newsUndo", {})

    def test_company_news_for_the_reading_room(self):
        self.add()
        rows = [row("8-K", 1, filed="2030-02-20", items="2.02,9.01"), row("8-K", 2, filed="2030-02-19", items="5.02"), row("8-K", 3, filed="2029-11-01", period="2029-10-31", items="2.02,9.01"), row("10-Q", 4)]
        self.replies[filings.endpoint(CIK)] = submissions(rows)
        found, = self.desk.releases(CIK)
        self.assertEqual((found["items"], found["folder"]), (["Earnings results"], self.url(1, "")))
        self.assertTrue(found["indexUrl"].startswith(found["folder"]))
        self.replies[self.url(1, "news.htm")] = b"<p>x</p>"
        self.assertEqual(self.desk.paper(self.url(1, "news.htm")), b"<p>x</p>")
        with self.assertRaises(ValueError):
            self.desk.releases(OTHER)
        for url in ("https://www.sec.gov/other.htm", self.url(1, "../x.htm"), "https://evil.example/Archives/edgar/data/1/1/x.htm", self.url(1, "x.pdf")):
            with self.subTest(url), self.assertRaises(news.Unavailable):
                self.desk.paper(url)

    def test_limits_and_damaged_list(self):
        with patch.object(news, "MAX_COMPANIES", 1):
            self.add()
            with self.assertRaisesRegex(ValueError, "holds 1"):
                self.add("OTH-B")
        path = self.home / news.FILE
        for damage in ("[]", "{", '{"companies":[],"managers":[{"cik":"1","name":"x"}]}', "null"):
            path.write_text(damage)
            with self.subTest(damage=damage), self.assertRaisesRegex(news.Unavailable, "damaged"):
                self.add()
            self.assertEqual(path.read_text(), damage)

    def test_company_rows_items_and_insider_details(self):
        self.add()
        self.replies[filings.endpoint(CIK)] = submissions([
            row("4", 1, document="xslF345X05/form.xml"), row("8-K", 2, items="1.03,9.01", hour=14, document="e.htm"),
            row("8-K", 3, filed="2030-03-02", document="late.htm"), row("SC 13G", 4)])
        self.replies[self.url(1)] = form4(trade("P", "A"))
        found = self.company()
        self.assertEqual([r["form"] for r in found["rows"]], ["8-K", "4"])  # A future acceptance is left out
        self.assertEqual(found["rows"][0]["items"][0], ["1.03", "Bankruptcy or receivership"])
        self.assertEqual(found["rows"][1]["insider"]["purchases"][0]["shares"], "100")
        self.assertEqual(found["notice"], "")
        count = len(self.calls)
        self.assertTrue(self.company()["repeated"])
        self.assertEqual(len(self.calls), count)

    def test_evening_filing_dated_tomorrow_is_shown(self):
        self.add()
        late = ("8-K", accession(1), "2030-03-04", "2030-03-01", "2030-03-01T14:00:00.000Z", "e.htm", "8.01")
        self.replies[filings.endpoint(CIK)] = submissions([late])
        self.assertEqual(len(self.company()["rows"]), 1)

    def test_reassigned_ticker_is_reported(self):
        self.add()
        self.replies[filings.endpoint(CIK)] = submissions([], tickers=("NEWX",))
        self.assertIn("no longer lists", self.company()["notice"])

    def test_insider_reads_are_capped_and_continue(self):
        self.add()
        rows = [row("4", n) for n in range(1, 9)]
        self.replies[filings.endpoint(CIK)] = submissions(rows)
        for n in range(1, 9):
            self.replies[self.url(n)] = form4(trade("S", "D"))
        self.assertEqual(self.company()["unread"], 2)
        self.assertEqual(self.company()["unread"], 0)
        self.assertEqual(sum(".xml" in url for url in self.calls), 8)

    def test_one_bad_insider_report_does_not_hide_the_rest(self):
        self.add()
        self.replies[filings.endpoint(CIK)] = submissions([row("4", 1), row("4", 2), row("3", 3, document="old.txt")])
        self.replies.update({self.url(1): b"<html>", self.url(2): form4(trade("P", "A"))})
        found = {r["accession"]: r for r in self.company()["rows"]}
        self.assertEqual(found[accession(1)]["problem"], news.BAD_DATA)
        self.assertIn("Open the filing", found[accession(3)]["problem"])
        self.assertTrue(found[accession(2)]["insider"])

    def test_repeated_failures_do_not_block_other_reports(self):
        self.add()
        self.replies[filings.endpoint(CIK)] = submissions([row("4", n) for n in range(1, 8)])
        self.replies.update({self.url(n): b"<html>" for n in range(1, 8)})
        newest = [r["accession"] for r in self.company()["rows"]]
        good = newest[-1]
        self.replies[self.url(next(n for n in range(1, 8) if accession(n) == good))] = form4(trade("P", "A"))
        found = self.company()
        self.assertEqual(found["unread"], 0)
        self.assertTrue(found["rows"][-1]["insider"])
        self.assertEqual({r["problem"] for r in found["rows"][:-1]}, {news.BAD_DATA})

    def test_shared_report_is_judged_for_each_company(self):
        rows = [dict(form="4", accession=accession(1), acceptedUTC="2030-02-20T14:00:00Z", filingDate="2030-02-20",
                     periodEnd=None, indexUrl="x", items="", amendment=False, primaryUrl=self.url(1))]
        other = "0000000202"
        self.desk._store({"companies": [{"cik": c, "name": "Demo", "ticker": "DEMO"} for c in (CIK, other)], "managers": []})
        self.replies[self.url(1)] = form4(trade("P", "A"))
        with patch.object(self.desk, "_submissions", return_value=({"tickers": ["DEMO"]}, rows)):
            flags = [self.company(c)["rows"][0]["insider"]["otherIssuer"] for c in (CIK, other)]
        self.assertEqual(flags, [False, True])

    def test_amendments_link_only_to_a_certain_original(self):
        self.add()
        self.replies[filings.endpoint(CIK)] = submissions([
            row("10-Q", 1, document="q.htm"), row("10-Q/A", 2, document="qa.htm", hour=13), row("4", 3), row("4", 4),
            row("4/A", 5, filed="2030-02-22"), row("10-K/A", 6, document="k.htm")])
        original = "<dateOfOriginalSubmission>2030-02-20</dateOfOriginalSubmission>"
        self.replies.update({self.url(3): form4(trade("P", "A")), self.url(4): form4(trade("P", "A"), owners=("Someone Else",)),
                             self.url(5): form4(trade("P", "A", shares="90"), original=original)})
        found = {r["accession"]: r["amends"] for r in self.company()["rows"]}
        self.assertEqual(found[accession(2)], accession(1))
        self.assertEqual(found[accession(5)], accession(3))
        self.assertIsNone(found[accession(6)])

    def test_failures_use_fixed_messages_and_pause(self):
        self.add()
        for reply, text in ((OSError(CONTACT), "Could not reach"), (b"x" * (filings.MAX_BYTES + 1), "too large"),
                            (HTTPError("u", 500, CONTACT, {}, io.BytesIO()), "could not answer"),
                            (submissions([], cik=OTHER), "expected format"), (b"{}", "expected format"),
                            (HTTPError("u", 429, CONTACT, {}, io.BytesIO()), "refused"), (b"{}", "earlier request")):
            self.replies[filings.endpoint(CIK)] = reply
            with self.subTest(text=text), self.assertRaisesRegex(news.Unavailable, text) as caught:
                self.company()
            self.assertNotIn("Marker", str(caught.exception))
        count = len(self.calls)
        with self.assertRaises(news.Unavailable):
            self.company()
        self.assertEqual(len(self.calls), count)

    def test_redirects_and_other_hosts_are_refused(self):
        with self.assertRaises(ValueError):
            filings.RefuseRedirect().redirect_request(None, None, 302, "", {}, "https://example.invalid")
        for url in ("http://www.sec.gov/x", "https://www.sec.gov.example.invalid/", "https://example.invalid/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                filings.download(url, CONTACT)
        self.assertEqual(self.calls, [])

    def test_fed_needs_no_contact(self):
        self.replies[news.FED] = feed()
        with patch.dict(os.environ, clear=True), patch.object(sec_contact, "_saved", side_effect=key_store.Failure("none")):
            self.assertEqual(self.desk.dispatch("newsFed", {"optIn": True})["rows"][0]["title"], "Statement")
            with self.assertRaisesRegex(news.Unavailable, "No SEC contact"):
                self.add()
            self.assertFalse(self.desk.dispatch("news", {})["contact"]["ready"])
        self.assertEqual(self.calls, [news.FED])

    def test_press_is_read_on_request_and_never_by_the_ai(self):
        self.replies.update({news.PRESS: feed(news.PRESS_LINK + "a/", heading="Press story"), news.FED: feed()})
        with self.assertRaises(ValueError):
            self.desk.dispatch("newsPress", {})
        self.assertNotIn("Press story", json.dumps(self.desk.announced()))
        self.assertEqual(self.calls, [news.FED])
        for _ in range(2):  # A second press within a minute is answered from memory
            self.assertEqual(self.desk.dispatch("newsPress", {"optIn": True})["rows"][0]["title"], "Press story")
        self.assertEqual(self.calls, [news.FED, news.PRESS])
        self.replies[news.PRESS] = OSError("private path")
        self.desk._recent.clear()
        with self.assertRaisesRegex(news.Unavailable, "^Could not reach TechCrunch. Try again later.$"):
            self.desk.dispatch("newsPress", {"optIn": True})

    def follow(self, rows, texts):
        self.replies[filings.endpoint(FUND)] = submissions(rows, cik=FUND, tickers=(), name="Demo Fund")
        for n, text in texts.items():
            self.replies[f"{filings.ARCHIVE}303/{accession(n).replace('-', '')}/{accession(n)}.txt"] = text
        self.desk.dispatch("newsAddManager", {"cik": "303", "optIn": True})
        return self.desk.dispatch("newsManager", {"cik": FUND, "optIn": True})

    def thirteen(self, n, period, filed, form="13F-HR", hour=12):
        return row(form, n, filed=filed, period=period, document="xslForm13F_X02/primary_doc.xml", hour=hour)

    def test_quarters_amendments_and_changes(self):
        a, b, c, d = (f"00000000{n}" for n in range(1, 5))
        found = self.follow(
            [self.thirteen(1, "2029-09-30", "2029-11-10"), self.thirteen(2, "2029-12-31", "2030-02-10"),
             self.thirteen(3, "2029-12-31", "2030-02-12", "13F-HR/A"), self.thirteen(4, "2029-12-31", "2030-02-14", "13F-HR/A")],
            {1: report([("A", a, "100", "10", ""), ("B", b, "50", "5", "")], "09-30-2029"),
             2: report([("Wrong", d, "1", "1", "")]),
             3: report([("A", a, "300", "20", "")], amendment="RESTATEMENT", form="13F-HR/A"),
             4: report([("A", a, "15", "1", ""), ("C", c, "40", "4", "Call")], amendment="NEW HOLDINGS", form="13F-HR/A")})
        self.assertEqual([(r["issuer"], r["change"], r["shares"], r["previous"]) for r in found["rows"]],
                         [("A", "More", "21", "10"), ("B", "Not in latest", None, "5"), ("C", "New", "4", None)])
        self.assertEqual((found["count"], found["total"]), (2, "355"))
        self.assertEqual(len(found["quarters"][0]["filings"]), 3)

    def test_missing_prior_quarter_is_not_compared(self):
        rows = [("A", "000000001", "100", "10", "")]
        found = self.follow([self.thirteen(1, "2029-06-30", "2029-08-10"), self.thirteen(2, "2029-12-31", "2030-02-10")],
                            {1: report(rows, "06-30-2029"), 2: report(rows)})
        self.assertEqual(len(found["quarters"]), 1)
        self.assertEqual((found["rows"][0]["change"], found["rows"][0]["previous"]), ("", None))

    def test_wrong_quarter_and_nonfiler_are_refused(self):
        with self.assertRaises(news.Unavailable):
            self.follow([self.thirteen(1, "2029-12-31", "2030-02-10")], {1: report([("A", "000000001", "1", "1", "")], "09-30-2029")})
        self.replies[filings.endpoint(OTHER)] = submissions([row("8-K", 9)], cik=OTHER)
        with self.assertRaisesRegex(ValueError, "no recent 13F"):
            self.desk.dispatch("newsAddManager", {"cik": "202", "optIn": True})


class IsolationTests(DeskCase):
    def test_nothing_reaches_the_ledger_backups_or_contact(self):
        with oracle.OracleServer(self.home) as server:
            server.news = self.desk
            before = server.core.dispatch("events")
            self.replies[filings.endpoint(CIK)] = submissions([row("4", 1)])
            self.replies.update({self.url(1): form4(trade("P", "A")), news.FED: feed()})
            shown = json.dumps([self.add(), self.company(), self.desk.dispatch("newsFed", {"optIn": True})])
            self.assertEqual(server.core.dispatch("events"), before)
            server.core.dispatch("backup")
            for path in self.home.rglob("*"):
                if path.is_file() and path.name != news.FILE:
                    data = path.read_bytes()
                    for marker in (b"Demo Widgets", b"Marker Project", b"example.invalid", b"Example Person"):
                        self.assertNotIn(marker, data, path.name)
        self.assertNotIn("Marker", shown)
        self.assertNotIn("Marker", (self.home / news.FILE).read_text())

    def test_no_study_or_model_imports_the_page(self):
        root = Path(news.__file__).parent
        users = {p.name for p in root.glob("*.py") if "import news" in p.read_text("utf-8") or "from news" in p.read_text("utf-8")}
        self.assertEqual(users, {"oracle.py"})


@unittest.skipUnless(LINUX, "The private contact file is a Linux feature")
class ContactTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.file = self.home / sec_contact.FOLDER / sec_contact.FILE
        env = {k: v for k, v in os.environ.items() if k != filings.AGENT}
        for change in (patch.object(key_store.Path, "home", return_value=self.home),
                       patch.object(key_store, "require_desktop_user"), patch.dict(os.environ, env, clear=True)):
            change.start()
            self.addCleanup(change.stop)

    def test_save_replace_remove(self):
        self.assertEqual(sec_contact.state()["code"], "none")
        sec_contact.save(CONTACT)
        self.assertEqual((sec_contact.read(), sec_contact.state()["where"]), (CONTACT, "folder"))
        self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.file.parent.stat().st_mode), 0o700)
        with patch.object(key_store.os, "replace", side_effect=OSError), self.assertRaises(key_store.Failure):
            sec_contact.save("Second Project research@example.invalid")
        self.assertEqual(sec_contact.read(), CONTACT)
        self.assertEqual(len(list(self.file.parent.iterdir())), 1)
        sec_contact.remove()
        self.assertEqual(sec_contact.state()["code"], "none")

    def test_environment_wins_and_bad_values_are_not_repeated(self):
        sec_contact.save(CONTACT)
        with patch.dict(os.environ, {filings.AGENT: "Env Project research@example.invalid"}):
            self.assertIn("Env", sec_contact.read())
        with patch.dict(os.environ, {filings.AGENT: "not a contact\r\nX: y"}):
            self.assertEqual(sec_contact.state()["code"], "environment")
            self.assertNotIn("X: y", json.dumps(sec_contact.state()))
        with self.assertRaises(key_store.Failure):
            sec_contact.save("Nope")

    def test_open_or_linked_files_are_refused(self):
        sec_contact.save(CONTACT)
        self.file.chmod(0o644)
        self.assertEqual(sec_contact.state()["code"], "files")
        self.file.unlink()
        self.file.symlink_to(self.home / "elsewhere")
        self.assertEqual(sec_contact.state()["code"], "files")
        self.file.parent.chmod(0o755)
        self.assertEqual(sec_contact.state()["code"], "folder")

    def test_window_and_status_never_repeat_the_address(self):
        import connections
        import contact_window
        self.assertEqual(contact_window.submit("Marker   Project", " research@example.invalid "), "")
        self.assertEqual(sec_contact.read(), CONTACT)
        self.assertNotIn("Marker", contact_window.submit("Marker", "broken"))
        desk = connections.Connections()

        def missing(service):
            raise ValueError(connections.stock_feed.HELPERS[service]["none"])
        with patch.object(desk, "_run", return_value={"code": "none", "where": None, "copies": [], "movable": False}), \
                patch("connections.stock_feed.ask", side_effect=lambda service, *_, env: missing(service)):
            shown = desk.dispatch("connections", {})
            self.assertEqual([s["state"] for s in shown["services"]], ["none", "none", "none", "saved"])
            self.assertNotIn("Marker", json.dumps(shown))
            for action, extra in (("connectionMove", {"confirm": "move"}), ("connectionChoose", {"use": "store"}),
                                  ("connectionAdd", {"contact": CONTACT})):
                with self.assertRaises(ValueError):
                    desk.dispatch(action, {"service": "sec", **extra})
            with patch("connections.subprocess.Popen") as start:
                start.return_value.poll.side_effect = [None, 0]
                start.return_value.stdout = io.BytesIO(b"saved\n")
                self.assertTrue(desk.dispatch("connectionAdd", {"service": "sec"})["window"])
                command = start.call_args
                self.assertTrue(command.args[0][-1].endswith("contact_window.py"))
                self.assertNotIn("Marker", str(command))
                self.assertTrue(desk.dispatch("connections", {})["window"])
                self.assertEqual(desk.dispatch("connections", {})["notice"], "SEC contact saved.")
            shown = desk.dispatch("connectionRemove", {"service": "sec", "confirm": "remove"})
            self.assertEqual(shown["services"][1]["state"], "none")


if __name__ == "__main__":
    unittest.main()
