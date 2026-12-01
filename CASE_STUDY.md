# CreditIQ technical case study

A subcontractor can face a cash gap between paying project costs and collecting an invoice. A construction lender has to make two decisions on different clocks. At origination, it needs to estimate the chance principal remains unpaid past a set date. After origination, it needs to estimate when the existing book will return cash. CreditIQ models both decisions on synthetic data.

## What changed when the clock moved

Transaction and repayment records carry event and availability timestamps. A transaction dated before an application can still arrive too late to score it. The DuckDB feature query enforces both tests. A separate 94-day maturity rule allows the 90-day outcome to resolve with up to four days of feed delay. The validation and holdout cohorts start after the prior cohort's labels can be used.

Logistic regression won model selection on validation Brier score. XGBoost later had the best holdout AUC and Brier, which is useful evidence for a future experiment. The simulator keeps the earlier champion decision fixed. The champion's mean prediction came in about seven percentage points below the holdout event rate despite a score PSI of 0.0092. A score distribution can stay stable when the relationship between scores and outcomes changes.

## What the book can collect

Month-end states use posted repayments and a 60-day contractual due date. Roll rates count the next state of each open loan with a consecutive observation. Vintage rates use the full observed origination cohort, including paid loans. The separate timing model handles unpaid observations through right censoring and conditions cash forecasts on loan age. Four forward 30-day snapshots provide a check against posted collections.

This design gives a reviewer several things to question directly in the app. Change cash coverage and see the three origination models respond. Compare calibration with ranking performance. Trace portfolio exposure to month-end balances. Change recovery and stress assumptions and see how they affect a clearly labeled illustrative loss estimate.
