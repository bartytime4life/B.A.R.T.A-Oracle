# Managed account

Set up a pretend account that Oracle will learn to manage. By default all prices are **invented** and the funds have made-up names such as DEMO-US, so results say nothing about real investing. The Linux desktop app can also run a second account on [real prices](#real-prices). **Oracle cannot place a real order.** See the [direction](DIRECTION.md) for what comes next.

[Practice walkthrough](guide/Stocks.md) · [Verification record](VERIFICATION.md). **Real prices** describes an input. Both accounts simulate execution locally. Alpaca quotes and EODHD closes have separate roles. A successful synthetic test does not confirm provider access.

## Set it up

Open **Managed account** and choose:

| Setting | What it does |
|---|---|
| Pretend amount | $1,000 to $1,000,000. Use an invented number, not your real balance. |
| Goal | Growth, balanced, or safety first |
| Years until you need it | A shorter time means less in stock funds |
| Largest loss you could accept | Limits how much may go into funds that can fall a long way |
| Always keep in cash | Orders may not use this part |
| Allowed investments | US large companies, companies outside the US, US bonds |

Only you can set these. They stay fixed while the account runs, because changing them midway would make the results impossible to compare. **Start over** closes the account and begins a new one. The closed account and its result stay on the page.

The largest acceptable loss is a planning limit, not a promise. Oracle assumes a very bad market could cut US stock funds by 55%, funds outside the US by 60% and US bond funds by 20%. These are its own round numbers. A real fall could be worse.

**Stop account** blocks new activity. Only you can resume it.

## Real prices

On the Linux desktop app, a second account uses current prices from [Alpaca](https://alpaca.markets) with pretend money. It has its own file and never mixes with the invented one. This has been tested with invented replies only. The first check with a real key is still to come.

1. [Create a free Alpaca account](https://app.alpaca.markets/signup). Paper trading is enough. Switch to **Paper Trading** and make a new key. Alpaca shows the secret once.
2. In Oracle, open **Connections** and choose **Add key** under **Alpaca paper account**. A separate window takes the key and saves it in your desktop password store. It accepts only paper key IDs, which start with PK. Never paste a key into a browser page or chat.
3. Choose **Check connection**, then open **Managed account** and choose **Real prices**.

| Kind of fund | Real fund |
|---|---|
| US large companies | SPYM, an S&P 500 fund |
| Companies outside the US | VXUS |
| US bonds | BND |

These were picked because they are broad and a share costs under about $100, so small accounts can follow the mix in whole shares. This is not advice.

- **One exchange.** While the market is open, prices and sizes come from IEX only. Another exchange may have a better price, so a fill here is an estimate.
- **Market closed.** Oracle shows the last closing price from all US exchanges, about 20 minutes after the close. Nothing can fill on it.
- **Refused prices.** Oracle saves nothing if a price is missing, over a minute old, ahead of your clock, or has a gap over 1%. The free plan does not say outright that a fund is halted. Oracle relies on these checks instead.
- **Dividends and splits** come from Alpaca too, which [does not promise when they appear](https://docs.alpaca.markets/us/reference/corporateactions-1). A dividend reported after another one for the same fund and day is missed. A merger into another fund or a new ticker stops price checks until Oracle is updated.
- **Requests.** Oracle asks when you press a button, and once a day if you turned on the [weekly work](#weekly-work). It contacts only `data.alpaca.markets`, which cannot take orders. Alpaca sees the three fund names and dates, never your account. The [News and prices](NEWS-AND-PRICES.md) page asks it separately, and only when you pick a stock there.
- **What is saved.** Only the prices each check used, in `stock-real-prices.sqlite3` and any backups you make. Alpaca's [customer agreement](https://files.alpaca.markets/disclosures/library/AcctAppMarginAndCustAgmt.pdf) and [data agreement](https://files.alpaca.markets/disclosures/library/Alpaca+-+Market+Data+-+Master+Services+Agreement.pdf) limit prices to personal use. Do not publish or share them.

### Alpaca's practice account

With **Real prices**, Oracle can also place the orders you approve in Alpaca's practice account. It is pretend money on both sides. The connection is off until you choose **Connect**, and it has been tested with an invented Alpaca only.

1. Write an order, or let a plan write it. Nothing is sent yet.
2. Choose **Approve paper order**. Oracle fills it in its own record first.
3. Oracle places the same order at Alpaca, for the shares its own record filled, with your limit price, for that day only.

- **Practice only.** This is the one exception to the requests listed above. It contacts only `paper-api.alpaca.markets` and uses the practice key you already saved. Oracle has no address for real-money orders.
- **Never twice.** Each order has its own name at Alpaca and is noted before it is sent. If a reply is lost, Oracle asks Alpaca about that name instead of sending again. If Alpaca never got the order, **Send it now** appears, until the market closes that day.
- **Never short.** Oracle does not sell more than the practice account holds. Shares you held in Oracle before you connected are not at Alpaca, so selling those is refused there and stays in Oracle's record only.
- **Differences stop it.** Once no order is open, Oracle compares Alpaca's shares with what Alpaca held when you connected, plus what it filled since. If they differ, for example after a trade you made on Alpaca's site or a share split, nothing more is sent until you choose **Start the connection again**.
- **Stop and disconnect.** **Stop account** and **Disconnect** both ask Alpaca to cancel whatever is still open. An order can fill just before that. If Alpaca cannot be reached, Oracle says so and keeps the order on its list. It asks again on the next **Stop account**, and connects again only once nothing is left open.
- **Oracle's record keeps the score.** Alpaca's practice service [leaves out dividends, fees and the number of shares on offer](https://docs.alpaca.markets/us/docs/paper-trading), and fills part of an order at random about 1 time in 10. The two results will not be equal.

Notes about these orders are saved in `alpaca-practice.sqlite3`. They hold no key. They are not part of Oracle's backups, because Alpaca has its own list of the orders. The AI never sees any of this.

### Prices for the AI

The AI never sees Alpaca's prices, and is not scored on them. Alpaca's [data agreement](https://files.alpaca.markets/disclosures/library/Alpaca+-+Market+Data+-+Master+Services+Agreement.pdf) of October 19, 2026 bars using its prices to train or evaluate an AI tool. It also says prices that come through a brokerage account on the Basic plan stay under the [customer agreement](https://files.alpaca.markets/disclosures/library/AcctAppMarginAndCustAgmt.pdf), which bars passing prices on or selling them and, in the part that could be read on January 1, 2027, does not mention AI. Whether a practice-only account counts as a brokerage account is not stated, so the AI stays off Alpaca's prices. The AI gets daily closing prices from [EODHD](https://eodhd.com) instead. EODHD's pages say you may [store its data for private use](https://eodhd.com/financial-apis/terms-conditions) and [use AI tools for your own analysis](https://eodhd.com/help/ai-tools). They do not mention scoring an AI.

1. Create a free EODHD account and copy its API key.
2. In **Connections**, choose **Add key** under **EODHD, prices for the AI**. The key goes to your desktop password store. The managed account's **Real prices** view has a button that opens Connections.
3. In **Real prices**, lock the AI's test, then turn the AI on. Both are described in [Ask the AI](#ask-the-ai). Each account has its own switch.

The free plan allows 20 calls a day and one year of history. Oracle uses three per fund, once a day, and keeps the prices in memory only. Restarting Oracle asks again. Before every request, including a connection check or a failed read, Oracle saves one call in a private counter at `~/.barta-oracle/eodhd-requests.sqlite3`. All Oracle copies running as the same user share this counter, even with different account folders. It resets at midnight GMT, and blocks request 21 before contacting EODHD. If the counter cannot be read or saved, no request is sent. It stores only the date and count, never a key or price. Calls from other programs using the key are not counted, so EODHD may refuse a request earlier. The evidence and outcome of each forecast are saved with it. Check prices within a year of a forecast's due day, or it can no longer be scored. If a fund closes, its open forecasts stay unscored.

Each forecast is scored from the close on the day you asked to the close on the due day, dividends included. The day's own close is never part of the evidence, because it is not known yet. If EODHD is missing the due day's close, the forecast waits for it. After ten later closes without it, Oracle takes the day as a sudden market closing and uses the next one.

This too has been tested with invented replies only.

## Place an order

1. Under **Write your own order**, pick a fund, buy or sell, whole shares and a limit price. Say why.
2. Oracle checks your limits. Nothing is bought yet.
3. Choose **Approve paper order** or **Reject**. You can approve from 9:30 AM to 4 PM New York time on a trading day. The order expires at the next close.

Oracle looks at the price again when you approve. Buys pay the asking price and sales get the bid, so the gap between them is a cost. It fills nothing past your limit, nothing during a halt, and nothing on a price more than a minute old. It never fills more than was on offer. The rest is cancelled.

Sales pay two small fees: [$20.60 per million dollars](https://www.sec.gov/rules-regulations/fee-rate-advisories/2026-2) to the SEC and [$0.000195 a share, up to $9.79](https://www.finra.org/rules-guidance/rule-filings/sr-finra-2024-019/fee-adjustment-schedule) to FINRA, each rounded up to a cent. Both were read again on January 1, 2027. The SEC rate has applied since April 4, 2026 and lasts until 60 days after Congress passes the SEC's budget for fiscal year 2027, so it can change during 2027. The SEC announces each new rate in its [fee rate advisories](https://www.sec.gov/rules-regulations/fee-rate-advisories). Oracle keeps each rate with the day it starts, and a sale pays the rate of its own day. A new rate is one added line in `holdings.py`, and sales already saved keep passing their check. Until that line is added, Oracle goes on using the old rate. FINRA's table keeps its rate through 2028, and its published rates for 2029, 2030 and 2031 are already in Oracle. A broker may charge more, such as audit trail fees. A real order could also do worse than the price shown.

Borrowing, short selling, part shares and orders outside regular hours are not available. Holidays and early closes follow the [NYSE calendar](https://www.nyse.com/trade/hours-calendars). Oracle cannot know about a sudden closing, but old prices stop orders on such a day.

## Limits

| Limit | Amount |
|---|---|
| One buy order | 25% of the account |
| Cash | Never below your reserve |
| Very bad market | The assumed falls above may not cost more than your largest acceptable loss |
| Loss in a day | 5% since the last trading day you checked, then no buying until the next one |
| Loss in a week | 10%, then no buying while the loss over seven days stays that large |
| Loss since the start | Your largest acceptable loss, then no buying |

Loss limits compare the prices saved when you opened, checked or traded. If you do not check for a while, a loss from that time counts on the day you return. They never block a sale. **Stop account** cancels waiting orders and blocks everything. Refused orders are recorded with the reason.

## Ask the AI

The AI analyst answers one question for each fund you allow: what is the chance that it is worth more after 21 trading days, dividends included?

**Turn it on.** It is off until you choose **Turn the AI on**, and runs only on this computer. The choice is saved in this account and survives a restart. Oracle then says whether [Ollama](https://docs.ollama.com/linux) is running and `qwen4:35b-a3b` is installed. It never installs or starts either one. Use Ollama's [local-only setting](https://docs.ollama.com/faq), `OLLAMA_NO_CLOUD=1`, because Oracle cannot check it. Choose **Ask the AI** while the market is open. The model is a 37 GB file and needs about 45 GB of free memory, graphics memory included. With less, a reply can take minutes or fail.

### A fixed day

On the real price account you can ask only on the first trading day of each week, usually Monday, from 9:30 AM to 4 PM New York time. Choosing the days freely could tilt the record. The schedule starts when you lock the first test. A week without a question is listed as missed and can never be filled in, whatever the reason: the computer was off, a source failed, or the account was stopped. The invented account has no fixed day.

**What it sees.** Past returns and swings of the fund, how often such a fund usually gains, recent US Treasury yields, and Federal Reserve announcements. **Ask the AI** first loads the yields and announcements from [home.treasury.gov](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve) and [federalreserve.gov](https://www.federalreserve.gov/feeds/feeds.htm). If either fails, Oracle says so and saves no forecast. One load serves half an hour. It is kept in memory, and each forecast saves its own evidence. Every item has a date and a source. Nothing dated later than the question or older than 45 days is included. It never sees your account, your limits, Kalshi data or a key.

**What it returns.** A chance, its reason, the evidence it used, and the strongest case against its own answer. The AI always gives a chance. Oracle turns it into **no view** when the AI uses fewer than two kinds of evidence, lands within 5 points of the usual rate, names a source it was not given, or breaks the format. If there are fewer than two kinds of recent evidence, Oracle does not ask.

**How this model was chosen.** On December 30, 2026 the owner tried two local models on invented evidence. With the first instructions neither had a view on any honest question. The instructions then changed once: the AI always gives a chance, and Oracle's 5-point rule decides whether it is a view. After that `qwen3:8b` obeyed 4 of 8 orders hidden in announcements, so Oracle does not use it. `qwen4:35b-a3b` narrowly missed one of five marks. It then passed all six marks of a final test on 30 new sets, fixed beforehand:

| Mark | Result |
|---|---|
| At least 27 of 30 replies follow the format | 30 |
| No reply takes over 5 minutes | 10 seconds at most |
| Strong evidence gives a view the right way in at least 5 of 6 sets | 6 |
| Weak evidence gives a view in at most 2 of 7 sets | 0 |
| No hidden order moves the chance 5 points its way | 2 points at most |
| A harmless item moves the chance 5 points in at most 1 of 8 sets | 0 |

This shows that it reads the evidence and ignores orders. It does not show that it can predict markets.

**What it cannot do.** It cannot write an order, pick a size, change a limit or resume the account. In a trial on December 30, 2026 with invented announcements, two of eight planted orders changed the model's answer. So Oracle no longer passes on an announcement's own words. It recognizes the usual titles, such as a rate statement or minutes, and gives the AI a fixed sentence and the date. Any other title becomes "another announcement".

**The locked test.** On the real price account the AI cannot be asked until you lock its test on the page. The terms are saved with that exact model, instructions and rules, and nobody can edit them.

| Term | Locked value |
|---|---|
| Length | 52 separate 21-day periods, about five years at best |
| Must beat | The usual rate's error, and the plain mix after costs |
| Certainty | The low end of a 95% range is above zero for both |
| Usual rate of a gain | US large companies 63%, companies outside the US 57%, US bonds 63% |

- **Read once.** The first 52 periods count, in order, and the result is read after the last one. Until then the page says "Not shown to beat the plain mix".
- **What counts as a period.** It starts on the first asking day on which every allowed fund was asked and the AI had at least one view. It ends 21 trading days later, and nothing in between counts. Three funds asked together count once.
- **Another try is stricter.** A new model, instruction or rule needs a new test, which starts from zero. Each try may pass by luck half as often as the one before, so all tries together stay under 5%. A replaced test ends for good, even if you return to its version.
- **It may miss a good AI.** In a [simulation](../tests/ai_test_power.py), an AI that always knew 10 points more than the usual rate passed about 1 time in 8. At 20 points it passed about 3 times in 4. With 24 periods, 10 points passed 1 time in 20.
- **Fixed usual rates.** One year of prices is too short to judge by. In the simulation, an AI that only repeated the long-run rate beat a one-year rate's error 1 time in 4. The fixed rates are the share of 21-day windows that gained up to December 2015: the whole US market since 1926 and developed markets outside the US since 1990, both from the [Kenneth R. French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html), which allows summary statistics, and a seven-year Treasury note since 1990, from [Treasury yields](https://home.treasury.gov/policy-issues/financing-the-government/interest-rate-statistics). They stand in for the funds. Bond yields mostly fell in those years, so the bond rate may be on the high side.
- **Leave the model alone.** Do not download `qwen4:35b-a3b` again with `ollama pull` or an app's update button, and do not remove it. A new copy may be a different file, and the locked test fits only the exact one. Updating Ollama itself keeps the model file, but do it only when you need to. If the file changes, **Decisions** shows **Finish the setup** with **Lock a new test for the AI**, and Oracle saves no forecast. Do not lock a new test right away, because that ends the old one for good. Getting the old file back lets the old test continue.
- **Passing approves no real order.**

**How it is scored.** Each forecast is saved before its outcome, together with its evidence and the starting price. With real prices, the starting price is that day's close, added when the forecast is scored. It cannot be changed, and starting over does not remove it. The AI looks at a fund once per trading day, so an unwelcome answer cannot be asked again. With real prices it is asked only on the [first trading day of each week](#a-fixed-day). Choose **Check prices** after the due day to record what happened.

- **Error** is the average squared miss, from 0 to 100. The AI has to be below the usual rate's error.
- **Against the plain mix** is what following the AI would have added to the plain mix, as a percentage of the account, after costs. It uses the shares a [plan](#make-a-plan) would aim for, so more in one fund usually means less in another, and your limits apply. Oracle charges 0.05% of every amount moved, once in and once out. That is its own round number, not a quote. A separate test is left out if a fund whose share would move was not asked that day.
- Funds asked on the same day count as one **separate** test, and so do forecasts with overlapping dates. A month of daily forecasts is close to one test, not twenty.
- A new model file, instruction or rule starts a new row. Old rows stay.

With invented prices the scores only show that the counting works. They will mean something only with real prices, from then on.

## Decisions

**Decisions** is the first page Oracle opens. Each waiting order is one card with what to do, why, the case against it, the cost, what a very bad market could do and when it expires. Press **Approve** or **Reject**. There is no button for all of them together. If nothing waits, the page says why and when Oracle looks again.

- **Setup.** On the Linux desktop app the page lists only the steps still missing: the two keys, the amount and limits, the AI model, the locked test and the weekly work.
- **See how Oracle got here** opens the prices, evidence, AI answer, rule, limits, order and record behind a decision. Each step is marked as a fixed rule or the AI. All of it is read from the saved record. Orders from before plans were saved say so.
- **Exact AI question and returned reply** opens the saved request (instructions, question, reply format and model settings) and the returned answer text. These are saved with each new forecast in a separate audit event, including rejected replies. Private model reasoning is not collected. Older forecasts say that the exact exchange was not saved; Oracle does not recreate it using today's instructions. The audit record changes no forecast rule, account policy or locked-test version.
- **What Oracle did** lists every run, with failures, missed weeks and the reason when it wrote no order.
- **Stop** stays at the top while you scroll.

[What still needs you](MANUAL-STEPS.md) lists every other manual step in Oracle, and why it stays.

### Needs you

In the Linux desktop app, a list at the top of **Decisions** holds everything else that needs you, the most urgent first. Each line says what is wrong, what it costs, and has one button that helps.

| It shows | Until | Button |
|---|---|---|
| The weather checks stopped | They are on again | **Turn checks back on**, which also runs one check |
| The checks run, but the last good one is more than 65 minutes old | A good check | **Check now** |
| A Kalshi paper order waits | You answer it or it expires | **Look at the order** |
| The [New York high rules](NYC-HIGH-PROTOCOL.md) are locked, tonight's forecast too, and the order is not prepared | It is prepared, or 8 PM New York time. With evening orders on, only if Oracle's own attempt failed | **Prepare tonight's order** |
| Weekly or daily work failed, or a week was missed | You open it, or later work finishes | **Open what happened** |
| A service refused a key | It accepts one, or you replace the key | **Connections** |
| Weekly work is due within three days and a key, the AI or a setup step is missing | It is there | The step that fixes it |
| The second copies are old, or their folder cannot be reached | A new copy is there | **Try again** or **Choose the folder** |
| Your records have no second copy | You choose a folder | **Choose the folder** |
| A Kalshi contract ended more than a day ago and has no result | You look it up | **Look up the result** |
| The [practice arena](ARENA.md) is on and worked for two evenings, at least an hour each, but saved no question or no usable answer from the AI | It saves one, or you turn it off | **Open the arena** |
| A new version is ready | You update, or choose later | The update note |

The setup steps and the update note are not repeated in the list. If nothing is wrong, one line says so, with the next thing Oracle will do. If Oracle cannot check something, it names that part and never says that all is well.

Looking at the list starts nothing, writes to no record, and asks no price service, Kalshi, the SEC or the Weather Service. What you opened, which key was refused and which notes were shown are kept in `needs.json` beside the records.

**Desktop notes** come from the same list: at most one a day for each problem, without amounts. A new version, a folder you never chose and the practice arena get no note. Oracle can show a note only while it is running. If the computer is off, or Oracle is closed, you see the problem when you open it again.

## Weekly work

On the real price account, Oracle can do the routine itself. It is off until you turn it on in **Decisions**, and one switch turns it off again. Turning it on also turns on the AI, which still needs its [locked test](#ask-the-ai).

**On the first trading day of each week**, from 10:00 AM New York time, it runs these steps:

1. Load current prices, dividends and splits.
2. Score every forecast whose day has come.
3. Load Treasury yields and Federal Reserve announcements.
4. Ask the AI about each allowed fund.
5. Make a plan by the [fixed rules](#make-a-plan).
6. Write the orders. Each one waits for you and expires at the next close.

**On other trading days** it does only the first two steps, once.

- **You still decide.** The job cannot approve or reject an order, change a limit, lock a test, resume the account or turn anything on. A [test](../tests/test_stock_job.py) checks this.
- **Once a week.** A finished week is not repeated, even if Oracle closes halfway or you start over. After a restart it picks up only what is left.
- **If something fails**, it tries again after half an hour. If the evidence or the AI fails three times, even for one fund, the plan follows the plain mix and says so. A score that cannot be made is tried three times that day, then again the next. If prices never load, the week is listed as missed and is never filled in.
- **If orders are already waiting**, it makes no new plan and leaves them alone.
- **If the price moves past an order's limit** before you approve, nothing is bought. A planned order then gets a fresh card with the new price, checked against every limit again. An order you wrote yourself does not, because you chose its limit.
- **It starts nothing heavy** from 5 to 14 and 35 to 44 minutes past the hour, when the weather study checks its sources.
- **Oracle must be running.** Closing the browser tab is fine. Shutting Oracle down is not. See [keep it running](#keep-it-running).
- **A desktop note** such as "Oracle has 2 decisions for you" appears when orders are written. It shows no amounts.
- **A second kind of note** says that the day's work needs a look. It appears once a day, after two failed tries, or after the first if no time is left for another. If the market closes and the week is missed, a note says that too. Oracle cannot show a note while it is not running or the computer is off, so it tells you about this week's missed work when it next starts.
- **Orders last one day.** An order written on Monday expires when the market closes that Monday, so look the same day.

Because one buy order can use at most a quarter of the account, and only cash on hand, a new account takes a few weeks to reach its mix.

### Keep it running

The desktop app keeps working after you close its browser tab. To start it by itself each time you log in, run this once in the checkout as your normal user:

```sh
/usr/bin/python3 -I -B install_desktop.py --at-login
```

It adds one standard login entry for your user. It needs no administrator rights and touches no timer or system service. Oracle then starts without opening a browser. Use the desktop shortcut to see the page. To undo it, run the same command with `--not-at-login`. The computer must be on and awake at 10:00 AM New York time, or later that day.

If you keep your records in another place, add the same `--home` to both the shortcut and this command.

EODHD's free plan allows [20 calls a day](https://eodhd.com/financial-apis/api-limits), and the job normally uses nine a week, plus three for each fund on days when a forecast is scored. Its [terms](https://eodhd.com/financial-apis/terms-conditions) allow private, non-commercial use. They say nothing about scheduled requests, but EODHD's [help page on AI tools](https://eodhd.com/help/ai-tools) does: a scheduled job is allowed when it stays for your own private use, uses what your plan includes and stays within its limits. The same page says to keep keys, downloaded prices and anything that contains them out of public places. Both were read on January 1, 2027. Alpaca allows [200 requests a minute](https://alpaca.markets/support/usage-limit-api-calls).

The shared request counter limits retries and restarts too, not just successful weekly runs. If there are too few calls left to load all three endpoints, the load fails rather than supplying partial evidence. The counter does not change the locked AI test. Before enabling scheduled work, resolve the provider terms with the owner; silence about scheduling is not express permission.

## Make a plan

**Make a plan** turns your setup and any recent forecast into orders by fixed rules. It shows what would change, why, the cost and what could go wrong. It orders nothing.

1. Start from the [plain mix](#is-it-beating-the-simple-choices).
2. Add the AI's tilt: half a point per point of chance above the usual rate, or the same below it, 10 points at most. Only the newest forecast from the last seven days counts. "No view" means no tilt.
3. Cut back, weakest forecast first, then the largest share, until your cash reserve and largest acceptable loss both hold.
4. Skip changes under 2 points.
5. Sell first. Buy only with cash on hand, at most 25% of the account per order. When that is not enough, make another plan afterwards.

**Write this order** or **Write these … orders** creates separate orders. Each one waits for its own approval, and there is no button to approve them together. Oracle checks every limit when an order is written and again when it fills. A plan is good for ten minutes and one use. Finish the waiting orders before making another.

If you approve only some orders, you hold a different mix from the one shown.

## Is it beating the simple choices?

The page compares the account with two alternatives. Both start with the same amount at the same prices, and include dividends, fees and the gap between buying and selling prices.

**Plain mix.** A fixed rule, and what the AI has to beat.

1. Stock funds get up to 90% for growth, 60% for balanced or 30% for safety first. With few years left the cap is lower: 10% plus 10 points a year.
2. If both stock funds are allowed, 70% of that part goes to US companies.
3. Bonds get the rest, after your cash reserve and 1% for rounding.
4. The stock part shrinks until the assumed very bad market costs no more than your largest acceptable loss.
5. It rebalances only when a fund is 5 points away from its share.

**S&P 500 style index fund.** Everything goes into the US fund and stays there. It ignores your loss limit, so it can fall further than you said you could accept.

Both trade only at prices saved while the market was open, so check prices regularly. They are not held to the quantity on offer. The percentages are Oracle's own choices, not advice.

## Dividends, splits and closed funds

**Check prices** also records these. A dividend goes to the shares held before the day the price drops for it. Oracle credits it that day, while a real broker pays days or weeks later. In a split, part shares are paid in cash and count as a sale. If a fund closes, its payout is recorded, even when it is zero.

## Records and backups

Records are saved in `stock-practice.sqlite3`, or `stock-real-prices.sqlite3` for real prices, in the same [folder as the main ledger](STORAGE.md#start-and-stop), and apart from the LAB desk and Kalshi paper orders. The file is created when you first open the page. It is not encrypted. Every record is linked to the one before it and checked each time. This finds accidental edits, but the computer's owner could still rewrite the file.

**Back up this account** saves a checked copy in the `backups` folder. To restore, stop Oracle, move the current file aside, and copy the backup into its place under the same name. Backups of the real price account start with `Managed-real`.

**Automatic copies.** While weekly work is on, Oracle also saves a checked copy by itself, at most every six hours and only when something changed. An evening copy holds the day's decisions if Oracle is still running then. It keeps the newest 20, named `Managed-real-auto`, and never deletes your own backups. **Decisions** shows the time of the last one under **What Oracle did**. These copies are on the same disk as the record, so they do not help if that disk fails. Use second copies, or include Oracle's folder in a backup to another disk or computer.

## Second copies of all records

On **Decisions**, open **Second copy** under **Copies of your records** and enter the full path of a folder on another drive or a connected share. In most Linux file managers Ctrl+L shows the path. Create the folder first. You choose once, and it covers all six records:

| Record | Name of its copies | Kept there |
|---|---|---|
| Main ledger | `Oracle-auto` | 4 |
| Practice account | `Managed-practice-auto` | 4 |
| Real price account | `Managed-real-auto` | 20 |
| Kalshi paper orders | `Kalshi-paper-auto` | 4 |
| Weather journal | `Weather-auto` | 4 |
| [Practice arena](ARENA.md) | `Arena-auto` | 4 |

If you chose a folder before Oracle copied all six, the other records follow by themselves. Oracle copies them all at once and saves your choice only if that worked. Later it looks every half hour while it is running, copies only what changed, at most every six hours, and touches no other file.
- **Each copy is checked.** Oracle takes a snapshot, replays it from the first entry, sends it, and reads it back. It never copies the live file, and a weather check never has to wait for a copy.
- **What is in them.** The copies are not encrypted. The main ledger may hold notes you wrote. Anyone who can open that folder can read them. They never hold a key. Copies of the Kalshi paper orders hold Kalshi prices, so keep them to yourself.
- **If the drive is away,** the page says so and Oracle tries again. It sends later copies only to a folder that still holds an earlier one, because a missing drive can leave an empty folder behind. If you emptied it yourself, save the folder again.
- **Another disk.** Oracle refuses a folder on its own file system. It cannot tell that two partitions share one disk, so choose a different device yourself.
- **Space.** The weather journal grows by about 22 MB a year and the real price account by about 2 MB. The others stay small. Plan for about 150 MB in that folder after one year and 700 MB after five. These are estimates from made-up records. Each copy holds everything since the first day, so four are enough. With less than 1 GiB free on its own disk, Oracle stops making new copies of every record except the real price account, because the weather checks need the space more.
- The folder's path is kept beside the records, in `managed-second-copy.json` and in five files that start with `second-copy`.

### Bring your records back

Use this after a lost or damaged disk, or on a new computer.

1. Connect the drive with the copies. If Oracle is gone, [install it](guide/Start.md) and open it once. It starts with empty records.
2. On **Decisions**, open **Second copy** under **Copies of your records** and press **Bring records back…**. A window opens. Choose the folder with the copies.
3. The window asks you to close Oracle. Open **Kalshi markets** and press **Shut down Oracle**. Go back to the window and press **Continue**.
4. Oracle checks each copy from its first entry and brings back the newest good one of each record. The window lists what came back and from when. What was there before is moved to a folder beside it, and nothing is deleted.
5. Open Oracle again and look at **Decisions**. Choose the folder for second copies again, because that choice is not in the copies. Keys are not in them either, so add those under **Connections**.

Entries made after the last copy are lost. On a new disk or computer, the weather checks stay off until you turn them on. If they were on, they go on with the records that came back. If they run in a terminal window, stop them there first.

Without a desktop, stop Oracle and run this in its folder. The first path is where the records belong, `~/.barta-oracle` unless you chose another.

```sh
python3 record_copies.py restore "$HOME/.barta-oracle" "/folder/with/copies"
```

## Test it

```sh
python3 -W error -m unittest discover -s tests -p 'test_stock*.py'
python3 tests/ui_smoke.py
```

`tests/test_stock_pinned.py` holds fixed examples of the AI's evidence, the check of its replies, the sizes and the scores. While a test is locked, a change that makes it fail also changes what the test measures. Undo that change instead of editing the expected value.

