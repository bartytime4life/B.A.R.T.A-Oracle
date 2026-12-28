# CPI forecast lab

**ABSTAIN.** Over 95 monthly first releases, the 12-month estimate trailed two simple baselines. The measured differences are uncertain. There is no evidence here of an advantage after trading costs.

## Reproduce the comparison

Open **CPI forecast lab** in the dashboard or the offline preview. Select the full window and Brier score, then try log loss and each period. Open **Inspect forecasts and misses** to see the cutoff, latest input and first print for each row. A Yes forecast at or above 50% is a display convention for reviewing misses. It is unrelated to pricing or execution.

The [study design](CPI53-PROTOCOL.md) and [calendar](../evidence/cpi53-calendar.json) were committed in af20d0b before scoring. The [existing archive](INFLATION-RATES.md) contains 258 usable releases across 263 months. Five omissions precede the evaluation period. Each prediction uses only the earlier first prints available before its cutoff. The latest 12 must be consecutive. Later reports may republish revised values. The replay ignores those columns, and the release timestamp serves only to reconstruct a cutoff. All 95 target months were previously available for inspection. This is a historical walk-forward exercise, with no untouched prospective test.

| Estimate | Brier | Log loss | Difference in Brier, 12 months minus row | Approximate 95% interval |
|---|---:|---:|---:|---:|
| Last 12 months | 0.24651 | 0.68933 | — | — |
| Last 6 months | 0.24342 | 0.68637 | +0.00309 | −0.01333 to +0.01951 |
| All earlier releases | 0.23048 | 0.65374 | +0.01603 | −0.00725 to +0.03932 |
| Constant 50% | 0.25000 | 0.69315 | −0.00349 | −0.04042 to +0.03344 |

The outcome was Yes in 33 of 95 cases. Results changed across periods. The 12-month Brier score was 0.28933 over 2008–2011 and 0.20278 over 2012–November 2015. The all-history benchmark scored 0.24791 and 0.21267 respectively. Choosing a period after observing outcomes would overstate the evidence. The uncertainty intervals allow serial correlation out to 12 months and remain approximate. Calibration bands treat trials as independent. No market price history was used.

Run from the checkout to regenerate the public research record and test the calculations offline.

```sh
python3 -B cpi_lab.py
python3 -W error -m unittest discover -s tests -p test_cpi_lab.py
```

## Separate, optional practice record

The [dated inputs](../evidence/cpi53-releases.json) are monthly seasonally adjusted headline CPI-U changes in tenths of a percentage point. Source — US Bureau of Labor Statistics, [archived releases](https://www.bls.gov/bls/news-release/cpi.htm), [current edition](https://www.bls.gov/news.release/cpi.nr0.htm), [calendar](https://www.bls.gov/schedule/news_release/cpi.htm) and [public domain guidance](https://www.bls.gov/opub/copyright-information.htm). Match each USDL identifier, reference month, initial publication time and Table A all-items column with the headline. The current edition link rotates. Review the archive after the next publication. [Seasonal factors](https://www.bls.gov/cpi/seasonal-adjustment/) can change. [FRED](https://fred.stlouisfed.org/series/CPIAUCSL) and [ALFRED](https://alfred.stlouisfed.org/series?seid=CPIAUCSL) index histories are separate cross-checks, excluded from first-print inputs.

The December 2026 practice rule requires the initial monthly change to exceed +0.2%. Eight of the preceding twelve prints cleared it. Adding one Yes and one No yields 9/14. No later data are used to evaluate historical strategies. No automatic updates. Recheck the schedule before confirming. The January 13, 2027 release is scheduled for 13:30 UTC. The local lock cutoff is January 12 at 13:30 UTC with at least 60 seconds of lead time required. The server stores 64.29% in the practice cohort only after explicit confirmation. A local clock cannot prove the real publication time. Void a changed or unclear case. After release, use a public evidence reference to resolve manually in the [journal](PREDICTION-LAB.md). An actual contract can allow corrections through expiration. Verify the specific terms independently.

## Other event sources

- For a target-rate question check the [Fed statement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm), [effective range](https://www.federalreserve.gov/monetarypolicy/openmarket.htm) and [meeting calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm). Monthly effective-rate averages cannot substitute for the target ceiling.
- For Central Park use the [NWS daily climate product](https://forecast.weather.gov/product.php?site=OKX&issuedby=NYC&product=CLI&format=CI) and [archive](https://www.weather.gov/wrh/Climate?wfo=okx). Check CLINYC for the local day, issue time, corrections and maximum. The December 26, 2026 example was issued December 27 at 01:35 EST. The 16:39 EST report for December 27 covered only through 16:00. Product version numbers rotate.
- Review the matching series and listing. General [CPI](https://kalshi-public-docs.s3.amazonaws.com/contract_terms/CPI.pdf), [Fed](https://kalshi-public-docs.s3.amazonaws.com/contract_terms/FED.pdf) and [temperature](https://kalshi-public-docs.s3.amazonaws.com/contract_terms/NHIGH.pdf) terms illustrate different measurement and correction rules. No contract match is asserted.

Fed and weather remain source examples pending separate frozen designs, issue-time forecast archives, correction histories and independent outcome verification. The calculator uses only temporary hypothetical inputs. Neither prices nor journal entries enter the public build.
