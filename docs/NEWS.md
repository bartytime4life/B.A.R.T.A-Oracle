# News and filings

Open **News & filings** under *Markets* to read current company filings, insider trades, fund holdings, Federal Reserve announcements and TechCrunch headlines. It also links to ten outside sources.

This page is for reading. Nothing on it is evidence, advice or a signal. One part has a second use: the [AI analyst](MANAGED.md#ask-the-ai) loads the same Federal Reserve announcements as dated evidence when you ask it. Nothing here feeds a study or an order, and the studies keep January 2016 onward sealed.

## SEC contact

The SEC asks each program that reads its filings for a name and email address. Without one, SEC refresh stays off. The Federal Reserve feed needs none.

- **Linux desktop app.** Open **Connections** and choose **Add contact**. A separate window saves it in `~/.barta-oracle-sec/contact.txt`, readable only by your user. The file is not encrypted.
- **Any system.** Set `ORACLE_SEC_USER_AGENT` before starting Oracle to a name, one space, then an email address. This setting wins over the saved file.

A project address works well if you prefer not to use a personal one. Oracle sends the contact only to the SEC. The page shows whether a contact is saved, never what it is.

## What each part shows

**Company filings.** Add up to 25 US tickers. Oracle matches each to an SEC company ID and saves the ID, because a ticker can later belong to another company. **Refresh all** asks the SEC about each company in turn and shows its newest 40 filings of the kinds that matter here. 8-K filings show their item numbers with short labels.

**Insider trades.** Oracle reads up to six new insider reports per company on each refresh. Refresh again to read more. A report with more than 200 trades in one table is not shown, only linked. Purchases, sales and everything else, such as grants, option exercises and shares withheld for tax, stay in separate lists and are never added together.
- Codes P and S include private deals as well as open-market trades.
- The 10b5-1 mark covers the whole form, not one trade.
- A missing price is shown as not stated. It is often explained in a footnote of the original.

**Expansion signals.** See the [next section](#expansion-signals).

**Fund holdings.** Follow up to five managers by SEC company ID. Oracle compares the latest quarter with the one before it.
- The report shows one day, can arrive 45 days later and leaves out short positions.
- "Not in latest" does not prove a sale.
- Amendments that replace a report and amendments that add to it are applied in filing order. If an amendment does not say which it is, Oracle shows nothing and points to the original.
- Values filed before January 3, 2023 were in thousands and are converted. Oracle warns when later values look too small.

**Federal Reserve.** Monetary policy announcements from its [official feed](https://www.federalreserve.gov/feeds/press_monetary.xml).

**Headlines from TechCrunch.** Technology and startup headlines from its [public feed](https://techcrunch.com/feed/), when you press **Load headlines**. Each is shown as written, credited and linked to the full story, which is what its [feed terms](https://techcrunch.com/rss-terms-of-use) ask for. Oracle does not save them, and the AI analyst never receives them.

**Links.** Oracle does not read these sites. A stock page link tells that site which stock you are viewing. See [what was checked for each source](SOURCES.md#current-reading-not-evidence).

An amendment links to its original only when exactly one earlier filing fits.

## Expansion signals

This section puts signs of growth and retreat side by side for the selected company. It does not add them up, score or rank companies.

**Reported numbers.** Choose **Load numbers**. Oracle reads the company's figures from the SEC and shows the latest full fiscal year and the one just before it.
- Each figure is the one first filed for that year in an annual report, with a link. A note appears if a later annual report gave another figure.
- Companies label their figures differently. Oracle accepts only the tags listed in `expansion.py` and prefers one that covers both years. A small note says what a figure includes. If none fits, it shows "Not reported", never zero.
- Capital spending at or above 1.2 times depreciation is called a hint of expansion. Below that is a hint of replacement. The 1.2 line is Oracle's own choice, not a tested rule. Inflation, acquisitions and accounting choices also move the ratio.
- Some companies include amortization in depreciation, which lowers the ratio.
- Foreign companies that do not file US annual reports in dollars show no numbers.

**Events.** **Refresh all** also groups the last 12 months of filings:

| Group | 8-K items | Other forms |
|---|---|---|
| Leadership | 5.02 | |
| Deals | 1.01, 2.01 | S-4, 425 |
| Money raised | 2.03, 3.02 | S-1, S-3, 424B5 |
| Pulling back | 1.02, 2.05, 2.06 | |

Item 5.02 also covers departures and routine pay changes. An S-3 can cover shares or debt and is often routine. One filing can appear in two groups.

**Truck counts.** **Check truck registry** asks the federal registry about ten public carriers, at most once a day. This needs no SEC contact. A failed carrier check can leave that row on hold while other valid rows are saved. Missing counts are unknown. See [Fleet monitoring](FLEET.md) for the list and whole-response checks.

**Growth is not a buy signal.** [One study](https://www.nber.org/papers/w9951.pdf) found that companies that raised investment the most later trailed their benchmarks. [Another](https://www.journals.uchicago.edu/doi/10.1086/674549) linked faster hiring to lower expected returns.

## Privacy

- Your watchlist is in `news.json` in your Oracle data folder, readable only by your user on Linux and macOS. It can reveal what you own.
- Oracle's ledger backup and exports do not include it. Copy the file yourself if you want a backup.
- Refreshing tells the SEC which companies you ask about, along with your contact.
- Results stay in memory and disappear when Oracle or its tab closes.

## Limits and errors

Oracle sends requests only when you press a button, at most five a second to the SEC. The same company, manager or feed is not fetched again within a minute unless insider reports are still unread. If the SEC refuses a request, Oracle waits ten minutes. One failure does not hide other results. The last good result stays visible with its time.

Oracle accepts only fixed HTTPS addresses at the SEC, Federal Reserve and TechCrunch, follows no redirects, limits reply sizes and refuses XML that defines its own entities.

### Live checks

- **December 28, 2026, SEC:** Old Dominion, Caterpillar and Walmart were loaded live. Revenue, capital spending, depreciation and one event from each group with entries matched the filings. None of the three had a real "Pulling back" event, so that group was checked later.
- **January 1, 2027, "Pulling back":** Nike, Ford and Starbucks were loaded live with Oracle's own code. Three events were compared with the filings, and the form, date and description matched: [Nike, March 9, 2026](https://www.sec.gov/Archives/edgar/data/320187/000032018726000020/nke-20260306.htm), a credit agreement ended (1.02), [Ford, December 1, 2026](https://www.sec.gov/Archives/edgar/data/37996/000003799626000197/f-20261130.htm), the end of production at a Cologne plant (2.05), and [Starbucks, September 24, 2026](https://www.sec.gov/Archives/edgar/data/829224/000082922426000145/sbux-20260922.htm), a restructuring plan (2.05). Item 2.06, an asset write-down, was not seen live. Nike's event shows a limit: it replaced the ended agreement with a new one the same day, so "Pulling back" does not always mean retreat.
- **Truck registry:** a request on December 28 was refused with HTTP 429, too many requests. On December 29 a reply arrived, but Oracle's own checks rejected it. On December 30 Oracle rejected one carrier's record, which then blocked all ten. On December 31 none of the ten form dates was in the one format Oracle accepted. Later that day, with that fixed, one check saved counts for all ten carriers. Trucks, drivers and form dates for ODFL, JBHT, SAIA and XPO matched their federal pages. See [Fleet monitoring](FLEET.md).

Other companies have not been compared this way. Automated tests use invented replies. To check a real refresh yourself:

1. Set up the SEC contact.
2. Add a ticker you know and choose **Refresh all**.
3. Open three filings from the table and compare the form, date and any insider trade with the SEC page.
4. Choose **Load announcements** and open one.
