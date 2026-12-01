# CreditIQ model cards

All models estimate the probability of principal still unpaid 90 days after a synthetic 60-day working-capital obligation originates. They use the same application-time cash summaries, contractor segment and borrower trade. All probabilities use a separate one-dimensional logistic calibration stage. Training uses 5,172 applications, calibration 1,099, validation 1,164 and independent temporal holdout 2,432. The generated report records all dates and metrics.

| Model | Fit | Holdout AUC | Holdout Gini | Holdout KS | Holdout Brier |
| --- | --- | ---: | ---: | ---: | ---: |
| CHAID | Training quintiles as nominal bins. Iteratively merges statistically similar or sparse groups. Uses Pearson chi-square, multiplicity adjustment for nominal partitions and screened predictors, minimum leaf 80 and maximum depth 3. | 0.7477 | 0.4954 | 0.3840 | 0.1748 |
| Logistic | Standardized numeric inputs, one-hot categories and L2 regularization. Champion selected on validation Brier. | 0.7724 | 0.5447 | 0.4110 | 0.1694 |
| XGBoost | 120 trees, depth 3, learning rate 0.05. Exact Tree SHAP in raw log-odds with additivity asserted on the full holdout. | 0.7792 | 0.5585 | 0.4193 | 0.1665 |

The baseline holdout Brier is 0.2076. The champion averaged 21.5% predicted risk against 28.5% observed, a 6.9 percentage-point shortfall at full precision. Its score PSI was 0.0092. PSI uses fixed training score deciles, duplicate cutpoint removal and a half-count adjustment. Calibration bins use fixed probability bands and report denominators. Quarterly backtests reuse the frozen model.

Predictive performance reflects correlations built into the synthetic generator. The holdout advances time and includes a deliberately higher event propensity. It may contain recurring borrowers and contractors. The models exclude their IDs. No subgroup fairness study, real-world label audit, economic policy optimization or external validation was performed.

## Payment timing

Segment-level Kaplan–Meier estimates time until a full settlement appears in the reporting feed. Applications open at the May 2024 fit cutoff are right-censored. Conditional survival produces collections forecasts for an existing open book over 30, 60 and 90 days. Long-outstanding accounts extend past the last observed event, where the survival curve stays flat. Single settlement, administrative censoring, static segments and limited recovery information constrain interpretation. The loss exhibit uses 90-day forward non-settlement as a default proxy, with fixed current exposure, adjustable LGD and a book-level odds shock.
