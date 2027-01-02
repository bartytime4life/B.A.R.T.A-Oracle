# Market odds

A page that shows what Kalshi's traders expect for the economy and the stock market, and checks whether that helps to see a stock move coming. It starts with an invented example. **Ask Kalshi now** reads the real odds.

It is a picture, not a strategy. Nobody has shown that these signals predict stocks. The page writes no order and changes no plan.

## What it shows

| Part | What it does |
|---|---|
| Lean | Compares four signs with 30 days ago: a recession this year, the S&P 500 at the end of the year, the next growth report and the next unemployment report |
| Next reports | The most likely inflation and interest rate result. They do not count as signs, because the same news can push stocks either way |
| Where the S&P 500 may end | Turns Kalshi's price ranges into one picture. Move the level to read the chance of ending below it |
| Second opinion | Puts Kalshi's recession chance beside the one that Treasury yields give |
| Who moves first | Compares daily changes in the recession chance with a stock or the whole market, up to five days apart |

## The rules

They were fixed before any real result was seen.

- **A price** is the middle of the best bid and ask. If the two are over 15 cents apart, the contract is not used.
- **A sign counts** from 3 points for a recession, 2% for the S&P 500, 0.3 points for growth and 0.1 points for unemployment. These limits are a judgment and have not been tested.
- **A lean** needs at least three signs that can be read, and two more on one side than the other.
- **Ranges** must meet and add up to between 85% and 125%. They are then scaled to 100%. For steps such as "above 2%", a higher step can never be likelier than a lower one, so neighbours that disagree share their average. The [Federal Reserve study](https://www.federalreserve.gov/econres/feds/kalshi-and-the-rise-of-macro-markets.htm) also splits steps into ranges, but uses last trades instead of bids and asks.
- **The second opinion** is the [New York Fed's formula](https://www.newyorkfed.org/medialibrary/media/research/capital_markets/Prob_Rec.pdf) with the average gap between ten-year and three-month Treasury yields over 21 business days. The New York Fed uses slightly different yields.
- **Who moves first** uses only the odds known when the stock market closed. It compares ranks, needs 60 days together and 30 days on which the odds moved, and shows the band that luck alone stays inside about 99 times in 100 for each bar. Eleven bars and many stocks still give a false hit now and then.

## What the evidence says

- Kalshi's odds were a good guide to **economic reports**. In the [Federal Reserve study](https://www.federalreserve.gov/econres/feds/files/2026010pap.pdf) they beat the usual survey for headline inflation, and matched it for core inflation and unemployment. It did not test stocks.
- We found **no study that shows they predict stocks**. One [study of crypto](https://arxiv.org/html/2604.01431v1) found that the recession odds improved forecasts of Bitcoin's swings by about 2%, and most of what it tried failed.
- **Very cheap contracts** have paid less than their price promised, according to [one study of Kalshi](https://www.karlwhelan.com/Papers/Kalshi.pdf). The Federal Reserve study found no such bias in the economic markets.

## Where the data goes

Kalshi's [Developer Agreement](https://assets.kalshi.com/Kalshi-Developer-Agreement.pdf) limits its data to a member's own trading on Kalshi. It bars collecting or storing it for anything else, and sharing it. So everything here stays in memory, is asked for again after ten minutes at the earliest, and is gone when Oracle closes. Nothing is exported, no AI sees it, and it reaches no forecast, arena question, plan or order.

Using the odds to think about stocks is not clearly covered by those words. Ask Kalshi before keeping a history, or before letting a stock strategy use the odds.

Stock prices come from Alpaca with your key, as on [News and prices](NEWS-AND-PRICES.md). Yields come from the US Treasury.
