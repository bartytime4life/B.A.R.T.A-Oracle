# New York high contracts and the weather forecast

Checked on December 29, 2026. This compares Kalshi's daily New York high contracts (`KXHIGHNY`) with the forecast Oracle locks in its [weather study](FORWARD55-PROTOCOL.md). It is not a strategy and approves no order.

**Result: the contract and the study measure the same thing, so a strategy can be written. The forecast's error history is the weak point, and the strategy's rules must deal with it first.**

## What was compared

| | Kalshi contract | Oracle's study | Match |
|---|---|---|---|
| Station | New York City (CLINYC) | Central Park climate report (CLINYC) | Yes |
| Source | The Weather Company, then the National Weather Service | National Weather Service | Different, see below |
| Value | Highest temperature of the day | Highest temperature of the day | Yes |
| Units | Whole °F in every settled result seen. The terms allow full precision. | Whole °F | Yes, so far |
| Corrections | First official final report. Changes after expiration are ignored. | A corrected or conflicting report is disputed and not scored | Different |
| Day | The named date | NWS climate day, in standard time all year | See below |

**Source.** Kalshi's current rules name The Weather Company, not the National Weather Service. Older copies of the contract terms still name the service. Settled results for the 46 days from November 13 to December 28, 2026 matched the service's Central Park report every time. That still allows a true mismatch rate of up to about 6%, and it covers only late autumn and early winter.

**Day.** In summer the climate day runs from 1 AM to 1 AM on New York clocks. Trading closes at 11:59 PM. A high after midnight is rare but possible. No summer day has been checked.

## Ranges

Each event has six contracts. One is below a number, four cover two degrees each, and one is above a number. In the events read, they cover every whole degree exactly once.

- "Between 46 and 47" pays on 46 and 47.
- "Greater than 47" pays from 48. "Less than 40" pays up to 39.

`kalshi_weather.py` turns a range into a chance. It uses the study's own distribution: the locked forecast high plus the 724 forecast errors from 2014 and 2015. A range's chance is the difference between two of the study's exceedance chances, so the six add up to 100%. Unknown range types are refused.

## Timing

| Event | New York time |
|---|---|
| Trading opens | 10:00 AM the day before |
| Study's morning forecast locks | 4:00 AM to noon the day before |
| Study's main forecast locks | 2:00 PM to 6:00 PM the day before |
| Trading closes | 11:59 PM on the day itself |
| Usual settlement | 7 to 8 AM the next day |

An order can therefore follow the main forecast. Prices after that also reflect newer forecasts, and readings on the day itself. An old forecast is at a disadvantage, so the order time matters. Two of the 46 settlements came later than the usual time, one by a week. Oracle reads each contract's own closing time.

## Mismatches and decisions

| Mismatch | Decision |
|---|---|
| The Weather Company decides the result, not the service | Continue. Paper orders settle on Kalshi's official result. Compare both sources each day and stop the strategy if they differ by a range. |
| A decimal value could fall between two ranges | Continue. Oracle never works out a result itself. |
| Corrected reports | Continue. The study and the paper order can end differently for one day. Keep both records. |
| Summer climate day | Recheck when clocks change in March, before trusting summer results. |
| **The error history is old and uneven** | **Correct before any order counts.** See below. |

Actual highs were above the forecast by 0.8°F on average in 2014 and by 2.0°F in 2015. The gap was 2.1°F in winter and 0.5°F in summer. A two-degree range is narrow enough for a shift that size to turn an apparent edge into a loss. The study keeps its fixed method. A strategy needs its own rule for this in its own protocol, such as a larger minimum edge or errors from newer forecasts, chosen without using the study's results so far.

## Limits

This check read public contract details and past results only. No forecast was scored against prices. No prices or order data are stored here. The rules were read from the open contracts, so read them again before writing the strategy, because Kalshi changes sources and closing times.

Sources: [Kalshi's contract terms](https://assets.kalshi.com/contract_terms/GLOBALTEMPERATURE.pdf), [older terms](https://kalshi-public-docs.s3.amazonaws.com/contract_terms/NHIGH.pdf), [Iowa Environmental Mesonet climate reports](https://mesonet.agron.iastate.edu/json/cli.py?station=KNYC&year=2026).
