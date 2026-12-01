# Implementation plan

1. Build seeded sources and SQL, then test event availability and maturity.
2. Fit CHAID, logistic regression and XGBoost, calibrate on earlier data, select on validation, freeze, then measure holdout.
3. Verify simulator, explanations and repeatability before portfolio work.
4. Add survival, cash flow and loan-month reporting. Reconcile with source SQL.
5. Run a clean local deployment, capture the app, package source and record verified results.
