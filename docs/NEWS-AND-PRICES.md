# News and prices

Open **News and prices** to see what a stock did when its news came out. One chart shows the last year of the stock and of the market, with a mark on every day that had news. Blue is a much better day than the market, red a much worse one, and a hollow mark a day like any other.

Until you pick something, the page shows an invented example and says so.

## Using it

1. Pick **The whole market**, or a company you follow in [Reading](READING.md) or [News & filings](NEWS.md).
2. Point at the chart, or use the left and right arrow keys, to go from news to news. Press a mark to see that day's numbers and the article, where Oracle has it.
3. **Every news day** lists the same days as bars. The shaded part is a normal day, so a bar that leaves it was unusual.
4. **Which kind of news came with bigger moves** compares kinds that happened at least twice, such as earnings results.

Real prices need the Linux desktop app and your [Alpaca key](MANAGED.md#real-prices).

## What it shows

| | |
|---|---|
| Which day counts | News from before the market closed counts that day. Later news counts on the next trading day. |
| The move | From one closing price to the next, minus what the S&P 500 fund SPY did. The whole market is shown as it is. |
| A normal day | The middle 90% of the last year's days without news. With fewer than 60 such days, the page does not say what is normal. |
| Chance | 1 in 10 ordinary days is outside that range too. The page says how many unusual days chance alone would give. |
| Five trading days later | From the close before the news to the close of the fifth trading day, counting the day itself |
| A missing price | News on that day, or on the day after it, is left out and the page says how much. |
| A changed ticker | If the SEC no longer lists the ticker for the company, Oracle shows no chart, because the prices could be another company's. |

## What it cannot show

**After the news does not mean because of the news.** Other things happen on the same day, and prices often move before the news is out. A few events a year are too few for a rule, and nothing here is a forecast or a reason to buy or sell.

For a company, the news is what it reported to the SEC on Form 8-K, and articles in Reading that name it. News that only other sites had is missing, and a day with such news counts as a normal day. For the market, it is the Federal Reserve's decisions and minutes, whose own list reaches back about six months.

## Requests and privacy

Nothing is loaded until you pick something. Then Alpaca learns which stock you look at. The SEC receives your [saved contact](NEWS.md#sec-contact) and the company, or the Federal Reserve's site gets a request for its public list. Prices stay in memory for ten minutes and are never saved.

No AI, forecast, plan, order or arena question reads this page, and a [test](../tests/test_reading.py) checks that. Alpaca's data agreement does not allow its prices to be used to evaluate an AI.

## Checked so far

Tested with invented prices, filings and articles. The Federal Reserve's real list was read on January 2, 2027. No chart has been drawn with real prices or real SEC filings yet.

[Page](../web/moves.js) · [Prices and news](../moves.py)
