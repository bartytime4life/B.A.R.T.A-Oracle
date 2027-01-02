# Where Oracle is going

## The goal

Oracle should be an AI-driven stock market tool. You enter an amount, a goal and your limits. Oracle joins past and present data, makes dated forecasts, and manages the investments with you.

A forecast here is a probability with a date, scored after the outcome. It is never a certainty or a promised return.

**Today all money is pretend and you approve every order.** Real orders are not approved. They need a strategy that passed its locked paper test and the owner's separate yes ([#96](https://github.com/bartytime4life/B.A.R.T.A-Oracle/issues/96)).

## The user's path

| Step | What should happen | Today |
|---|---|---|
| Add money | Enter a pretend amount | [Works](MANAGED.md) |
| Set a goal and limits | Goal, years, largest acceptable loss, cash reserve, allowed funds | [Works](MANAGED.md) |
| Get a forecast | The AI reads dated evidence and gives a probability, its sources and the strongest opposing case, or "no view" | [Local analyst](MANAGED.md#ask-the-ai) off by default. Invented series or separate EODHD inputs on Linux. Simulated replies only |
| See a proposed portfolio | Tested code turns forecasts into orders inside the limits, with costs and what could go wrong | [Paper plans](MANAGED.md#make-a-plan) under fixed limits. Live provider behavior unverified |
| Approve | One order at a time | [Works](MANAGED.md#place-an-order), one at a time |
| Follow results | Beside a plain mix and an S&P 500 index fund, losses included | [Works](MANAGED.md#is-it-beating-the-simple-choices) |
| Stop | One button | Works for each paper desk separately |

## Who does what

| | May | May not |
|---|---|---|
| **AI** | Read the evidence it is given, forecast, name its sources, argue the other side, say "no view" | Pick sizes, change limits, write or approve orders, resume after a stop, see keys |
| **Tested code** | Check the evidence and the AI's reply, work out sizes, enforce limits, keep records, score | Approve an order, hide a loss |
| **You** | Set the amount, goal and limits, approve or reject each order, stop, start over | |

News, filings and posts are data. Text inside them is never an instruction to the AI.

## Stages

Each stage works before the next one starts.

1. **Account setup.** Amount, goal, years, largest loss, cash reserve and funds. A few broad index funds and cash.
2. **Paper ledger.** Whole shares, limit orders, regular hours, one approval per order ([#91](https://github.com/bartytime4life/B.A.R.T.A-Oracle/issues/91)). It runs on invented prices, labeled as invented, with a separate account for real ones.
3. **Plain mix.** A fixed mix that rebalances by rule. The AI has to beat this.
4. **AI analyst.** Forecasts are saved before the outcome and scored against how often the event usually happens.
5. **Proposed plan.** Code turns forecasts into orders that wait for approval.
6. **Real prices, still pretend money.** The account can run on [Alpaca's prices](MANAGED.md#real-prices). The AI reads [EODHD's closing prices](MANAGED.md#prices-for-the-ai) instead. The count that matters starts with the first live forecast ([#90](https://github.com/bartytime4life/B.A.R.T.A-Oracle/issues/90), [#92](https://github.com/bartytime4life/B.A.R.T.A-Oracle/issues/92)).
7. **Orders at a practice broker, still pretend money.** Each order you approve can also be placed in [Alpaca's practice account](MANAGED.md#alpacas-practice-account) ([#94](https://github.com/bartytime4life/B.A.R.T.A-Oracle/issues/94)). On January 2, 2027 the owner chose to build this before a strategy passes its test. It is off until you turn it on.
8. **Real orders.** Not approved.

## How success is measured

- **Only forecasts made ahead of time count.** A language model may already know what past markets did, and [telling it to ignore that does not work](https://arxiv.org/html/2504.14765v2). Its backtests prove nothing about skill. [A test for this](https://arxiv.org/abs/2512.23847) found that models forecast better on dates they may remember, and that the effect fades after their training ends.
- **Forecasts** are compared with a simple base rate. **The account** is compared with the plain mix and with an S&P 500 index fund, dividends and costs included.
- **The AI's test is locked before its first real forecast**: [52 separate periods, about five years](MANAGED.md#ask-the-ai). Passing approves no real order.
- A new model, instruction or rule starts a new count, and a stricter test. The old count stays visible.
- "No view" is a good answer when evidence is weak. How often it happens is shown.
- An honest result may be that the AI adds nothing. Then the plain mix is the better product.

Expect that result until shown otherwise. In [one test of six models over 91 runs](https://arxiv.org/pdf/2611.19530), none had a significant edge after market exposure was removed.

The [practice arena](ARENA.md) gives an earlier hint on quick public questions. It is a separate count and proves nothing about investments.

## A simpler menu

The menu had 43 pages in six groups, most of them finished studies. Proposed order:

1. **Managed account**
2. **Markets**: overview, news and filings, Kalshi
3. **Forecasts**: forecast center, journal, event intelligence, CPI
4. **Your records**: decisions, data, health, connections
5. **Practice tools**: wealth simulator, strategy lab, market replay, LAB paper desk, research council
6. **Research archive**: 26 finished studies, folded away by default

No page, study or failed result is removed.

Since January 2, 2027 the menu starts short: Decisions, [Big picture](BIG-PICTURE.md), [Strategies](STRATEGIES.md), [Market odds](MARKET-ODDS.md), Managed account, [Reading](READING.md), [News and prices](NEWS-AND-PRICES.md), Ask Oracle, Practice arena and Settings. Everything else is under **All pages**, which has a search box. **Show the full menu** brings the groups above back, and Oracle remembers the choice.

## Lines that do not move

- Existing studies stay sealed from January 2016 onward. The managed account uses current data under its own rules and never scores or retunes an old study.
- The [weather study](FORWARD55-PROTOCOL.md) and the [New York high rules](NYC-HIGH-PROTOCOL.md) run unchanged.
- Kalshi data stays on this computer and never goes to a hosted AI.
- The AI model runs on this computer and is off by default. A paid or hosted one needs the owner's yes.
- Managing other people's money is out of scope. It can require registration as an investment adviser.
