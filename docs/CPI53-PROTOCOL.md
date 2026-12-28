# CPI research design · 27 December 2026

This is a new descriptive study on previously inspected public data. Freeze before computing scores. Leave the macro archive, its measurement protocol, all portfolio studies and their reserved samples unchanged. No market evaluation on 2016 or later observations. No fitted parameters, threshold search, economic returns, order logic or promotion.

## Question and population

Will the first published monthly change in seasonally adjusted US city average CPI-U, all items, be strictly above +0.2%? Use the BLS headline in tenths of one percent. A print of +0.2% is No. Missing, ambiguous and withheld values are unknown. This is a research question independent of any particular contract.

Use the pinned archive in macro.py, first print only. Keep the 1994–2007 observations as initial history and evaluate every month from January 2008 through November 2015 inclusive in chronological order. Require coverage of all 95 target months. The population receipt commits the target calendar, release timestamps and source identifiers without outcomes. Do not fill unmatched releases or use later republications. For each row reconstruct information available strictly before a cutoff 24 hours before its recorded release. Actual release times are retrospective scheduling anchors, never predictors. Require the preceding 12 consecutive prints and at least 60 earlier prints. Publish missingness and stop on a broken evaluation window.

## Frozen estimates and diagnostics

For k Yes prints among the previous 12 months, use (k+1)/14. Compare with the same smoothing on the last six months, all eligible history to date, and a constant 50%. Score each identical set with mean squared error (Brier) and mean negative natural log probability of the observed outcome. Report model minus baseline paired loss differences with approximate 95% intervals using Bartlett-weighted lag 12 autocovariances, denominator n and normal critical value 1.96. Negative differences favor the model. Show subperiods 2008–2011 and 2012–2015, five fixed equal-width calibration bins with Wilson intervals, every miss and a reproducible ledger. No subgroup selection. Small dependent samples limit inference. The exercise is retrospective and cannot establish a prospective edge.

## Separate forward exercise

Use only the 12 original BLS announcements from December 2025 through November 2026 for one unscored December 2026 practice question. No bridge across the archive gap. Use the same 12- and six-month estimates, plus 50%. Require dated releases, a verified schedule, a complete window and an unexpired cutoff. Lock only on explicit local confirmation. Never auto-resolve. A changed schedule or ambiguous initial release invalidates the exercise. Do not infer contract equivalence, profitability or market prices. Use separately entered pre-cutoff paper benchmarks only. Other event families stay unscored pending independent designs and time-stamped source histories. ABSTAIN.
