# Practice arena

The [AI's investment test](MANAGED.md#ask-the-ai) needs about five years. The arena asks the same local model quick public questions that settle in days, so you learn sooner whether its numbers mean anything. No money is involved, not even pretend money. Nothing in the arena changes the investment test.

Open **Forecasts → Practice arena** in the Linux desktop app.

## Start it

1. Read the page of rules and press **Lock the rules**. Only you can do this. A later change to the model, a question or a rule starts a new count, and the old one stays visible.
2. Press **Turn on**. It is off until you do. While Oracle is open it writes questions between 6:00 and 11:30 PM New York time, asks the AI, and settles earlier ones.

The arena stays quiet while the weekly account work or a weather check may be running. A day when the computer is off is counted as missed and never filled in later. If two evenings of work bring no question or no usable answer, **Needs you** on the **Decisions** page says so. To know that, Oracle keeps the times of its last four evenings in `arena-evenings.json` beside the record.

## The questions

| Question | How often | Answer comes from | Simple rule |
|---|---|---|---|
| Will tomorrow's high be above the normal high? | Daily, eight cities | First full daily climate report from the [National Weather Service](https://api.weather.gov) | The city's usual rate, plus 1.5 points for each degree the last full report was above normal, kept between 20% and 80% |
| Will the 2, 10 and 30-year Treasury yields end next week higher? | Weekly | [US Treasury](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve) daily rates | 50% |
| Will the US average price of regular gasoline be higher next Monday? | Weekly | [Energy Information Administration](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=EMM_EPMR_PTE_NUS_DPG&f=W) | 67% after a rise, 31% otherwise |

New York is left out because the [weather study](FORWARD55-PROTOCOL.md) uses it. The usual rate of each city and the weather rule come from NOAA's daily records for 2018 to 2025. The rule was fitted on 2018 to 2022 and checked on 2023 to 2025, where, with one usual rate of 52% for all cities, its squared error was 0.232 against 0.249 without the last report. In weekly Treasury data from 2020 to 2026 the yields rose in 50% to 51% of weeks, and the last change did not help.

Gasoline is different, because its price often keeps moving the same way. It rose in 49% of weeks from 2018 to 2025, in 67% after a rise and in 31% otherwise. The same rule fitted on 2018 to 2022 alone had a squared error of 0.230 from 2023 to 2026, against 0.253 for the usual rate. The price is measured on Monday and published on Tuesday, so the question closes before Monday begins.

A missing Friday yield counts as a holiday only once the next day is out. A page with a changed layout, another station's name or an impossible number is refused. A question without a usable report within five days is void and stays in view. Later corrections change nothing.

**Not included:** unemployment claims. The Labor Department publishes the first figure only in a PDF, which Oracle can't read reliably, and its table of earlier weeks refused Oracle's one request on January 2, 2027. Without those weeks there is no tested usual rate. Adding them later starts a new count.

## Who answers

- the AI once
- the AI three ways, averaged: asked plainly, asked to argue both sides, and asked for the chance of No
- the usual rate and the simple rule
- for weather, a chance worked out from the Weather Service's own forecast
- you, if you like. Your guess is locked before the question closes, and you see the AI's number afterwards.

The AI sees only the dated numbers shown with each question. It does not see the Weather Service's forecast, your guesses, or anything about your account. Text from an agency's page never reaches it.

## When it can say something

The score is the squared distance between the chance and what happened. Lower is better. Questions of one week are linked, so each week counts once. The arena judges only after 13, 26 and 52 weeks with at least 20 scored questions. The AI is ahead only if it beats **both** the usual rate and the simple rule by more than 2.6 standard errors.

`python3 scripts/arena_power.py` plays this with invented forecasters. In 1,000 made-up runs of each, the test said "ahead":

| Forecaster | Better than the rules by | Week 13 | Week 26 | Week 52 |
|---|---:|---:|---:|---:|
| Worse than the rules | −0.0050 | 0.1% | 0.1% | 0.1% |
| No skill | 0 | 0.9% | 1.1% | 1.4% |
| Small skill | 0.0025 | 3% | 6% | 9% |
| Medium skill | 0.0075 | 15% | 36% | 65% |
| Large skill | 0.0150 | 87% | 99.6% | 100% |

So large skill shows in about three months. Medium skill has a fair chance within a year. Small skill probably stays hidden, and "not shown" does not mean "none". The simulation assumes how strongly the cities move together, so real weeks may need more or less time.

Doing well here is not proof of skill with investments.

## Records

The record is `arena.sqlite3`, beside the others and linked entry by entry like them. It is included in the [second copies](MANAGED.md#second-copies-of-all-records). It may hold your guesses, so keep the file to yourself.

[Questions](../arena_questions.py) · [Record and schedule](../arena.py) · [Readers](../arena_sources.py) · [Tests](../tests/test_arena.py)
