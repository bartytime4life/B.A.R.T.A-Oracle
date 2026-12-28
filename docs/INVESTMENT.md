# Does heavy investment come before sales growth?

**Status: not run.** The rules, code and tests are ready. The SEC files have not been downloaded, so there is no result. The decision is **ABSTAIN**.

The study asks whether unusually high capital spending helps forecast next year's revenue growth. It does not test stock returns. The [frozen protocol](INVESTMENT-PROTOCOL.md) fixes the companies, formulas, dates and what counts as failure.

## Run it

You need an SEC contact, set up on the **Connections** page or in `ORACLE_SEC_USER_AGENT`. Use an empty private folder outside this repository.

```bash
python3 investment_study.py ~/oracle-investment --fetch
python3 investment_study.py ~/oracle-investment --receipt
python3 investment_study.py ~/oracle-investment --run
```

1. `--fetch` downloads 28 quarterly SEC files, 2009 to 2015, one at a time.
2. `--receipt` records their hashes before any outcome is calculated.
3. `--run` checks the hashes, runs the study once and saves `result.json` in the same folder.

Nothing is published automatically. A result needs review before it is added here, whether it passes or fails.

## What the tests cover

All tests use invented companies. They show that:

- changing later filings leaves earlier forecasts the same
- records accepted from January 2016 are refused
- a planted effect is found and random data fails
- companies that vanish are counted and can undo a pass

These tests do not say anything about real companies.
