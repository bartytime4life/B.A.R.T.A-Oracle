# Reading

Open **Reading** for articles as clean text: title, author, date, words, tables and a link to the original. No ads, tracking or pop-ups, because Oracle builds the page from the words alone and loads nothing else from the site. Pictures are left out, and a line says where.

Reading is for you. No article, summary or topic reaches the [AI that forecasts investments](MANAGED.md#ask-the-ai), the [arena](ARENA.md), a plan or an order, and a [test](../tests/test_reading.py) checks that. Nothing on the page says what to buy or sell.

## What each source gives

| Source | You get | Why |
|---|---|---|
| Federal Reserve news, speeches, testimony and staff notes | Full text | Public domain |
| Today in Energy, from the Energy Information Administration | Full text | Public domain |
| Company news filed with the SEC, for companies you follow | Full text of the news attached to an 8-K filing | The SEC lets its site's information be copied. The company may still own the words, so keep them to yourself. |
| TechCrunch | Headlines and links, not saved | Its feed terms allow that much |
| Bureau of Labor Statistics | Link only | The text is public domain, but its site refuses programs |
| Bloomberg, Reuters, CNBC, The Wall Street Journal and the others under **News & filings** | Link only | Their terms forbid copying, are unclear, or need a paid plan |

[The terms, with links and dates](SOURCES.md#articles). Oracle does not get around a paywall or a refusal.

## Loading

- **Refresh** asks every source once.
- **Load each morning** is off until you turn it on. It then loads on weekdays from 7 AM New York time while Oracle runs, and catches up once if Oracle was closed. Before you turn it on, it lists the sites it contacts. The SEC also receives your [saved contact](NEWS.md#sec-contact) and learns which companies you follow.
- The first time, each source gives its five newest articles, later at most ten. There is a second between requests, and loading waits for the weather study, the weekly work and the arena.
- An article is read once more after two days or later. If it changed, both versions are kept.
- If a site's layout changes, you see the title and link and a line saying the text could not be read. Half an article is never shown as a whole one.

## Articles from other sites

Most browsers can show an article as plain text, often without ads. The page explains how for Firefox and Chrome.

To keep an article you have open, copy its text and press **Add from clipboard**, then **Keep this article**. Oracle asks that site for nothing and keeps the text only on this computer. The AI skips it unless you allow it for that one article. Some publishers forbid that.

## What Oracle finds in an article

Fixed rules pick out companies, topics, dates and numbers, each with the words they came from. A company name that could mean two companies is left out. The names come from the SEC's list, which Oracle asks for only if you saved a contact, follow a company and have not hidden the SEC. Mistakes remain possible: a name in passing counts as a mention.

**AI summaries** are off until you turn them on under **Sources, summaries and storage**. The model on this computer writes at most three sentences and three claims. A claim stays only if its quote is in the article, word for word. That proves the words are there, not that the AI understood them. No real model has written a summary yet, so nobody has checked how often they are wrong.

## Where articles appear

| Page | What you see |
|---|---|
| Decisions | **Worth reading**: at most three unopened articles from the last seven days. Federal Reserve decisions come first, then companies you follow. |
| News & filings | Articles about the selected company, beside its filings |
| [News and prices](NEWS-AND-PRICES.md) | A mark on the price chart for each article that names the company |
| Ask Oracle | Titles, dates and links for questions such as "What did the Fed say in December?" |
| Look back | Only articles Oracle had already received by that evening |

## Storage and privacy

Articles are in `reading.sqlite3` in your Oracle data folder, readable only by your user on Linux and macOS. With every official source, expect about 45 MB after a year. The page shows the size now.

You can delete one article, one source or everything. Deleted articles are not loaded again. The [second copies of your records](MANAGED.md#records-and-backups) include this file, so a deleted article stays in an older copy until it is replaced.

The file keeps a chain of fingerprints, like the other records. The check notices a changed or missing article, and allows one you deleted.

## Checked so far

On January 2, 2027, Oracle's readers went through all 86 articles then in the five official feeds. Compared with the pages by a program, no words of the articles were missing. What was left out was furniture such as contact lines and "Return to text".

- **Energy articles:** the site refused Oracle's own request from the test computer, so those pages were fetched another way. Whether Oracle can load them on yours is not known.
- **SEC company news:** tested only with invented replies. The SEC refuses requests without a contact.
- **BLS:** refused the request, and its page points to a policy against automated reading.

## A fair test of article evidence

Nothing here is built. It says what would have to be true before articles could count as evidence for a forecast.

1. **Only the future counts.** A model may remember old articles and what followed, so a test on them proves nothing. Every forecast is saved before its outcome.
2. **Only what had arrived.** An article counts from the moment Oracle received it, not from its publication date.
3. **Two forecasts for each question,** the same model and wording with and without the articles. The difference is the result.
4. **Fixed first:** sources, model, wording, questions, number of forecasts and what counts as success, locked before the first one.
5. **Enough separate cases.** One Federal Reserve decision moves every fund, so forecasts from the same week are not independent. Expect years, as with the [AI's own test](MANAGED.md#ask-the-ai).
6. **After costs.** [One study](https://arxiv.org/html/2304.07619v6) found that an AI's reading of headlines could predict next-day moves, but its yearly score for return against risk fell from 6.54 in late 2021 to 1.22 in early 2024, and a round trip cost of 0.20% made it unprofitable.
7. **Hostile text.** In an earlier trial, 2 of 8 orders planted in invented announcements changed the AI's answer. Planted text has to fail every time first.
8. **Terms.** Each source must allow use by an AI. The public domain sources do. Others need a check.
9. **A count of its own.** Adding articles to the AI that is being tested now would end its locked test.

[Page](../web/reading.js) · [Store](../reading.py) · [Sources](../reading_sources.py) · [Rules for companies and topics](../reading_facts.py) · [Summaries](../reading_ai.py)
