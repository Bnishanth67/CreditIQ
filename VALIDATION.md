# CreditIQ validation log

Executed on Windows with CPython 3.12.14 on December 1, 2026.

| Command or check | Observed result |
| --- | --- |
| `python train.py` | Generated synthetic DuckDB and frozen model outputs. Fit 5,172, calibration 1,099, validation 1,164, holdout 2,432. |
| `python -m pytest -q` before portfolio work | 4 passed once artifacts were built and the UI check used a realistic startup timeout and the correct widget. |
| `uv pip sync --offline requirements.lock` in a clean project copy and fresh virtual environment | Installed all 51 pinned packages from the local package cache. |
| `python train.py` in the clean copy | `report.json` and `holdout.csv` matched the original build byte for byte. |
| `python -m pytest -q` | 7 passed. The tests cover multiway CHAID, stability of seeded sources, late and future transaction exclusion, label maturity, chronology, holdout reconciliation, full-holdout Tree SHAP additivity, simulator behavior, censoring ties, SQL exposure, vintage and roll-rate reconciliation, stress monotonicity, 30-day collections error and portfolio UI reconciliation. |
| `python verify_local.py --port 8519 --browser <Chrome executable>` | HTTP health returned `ok`. A fresh Chrome context changed and restored simulator cash inputs, opened all four views and captured screenshots. The verifier stopped the test server. |

## Issues found during verification

- The Windows Store Python alias could not start. Used a bundled Python 3.12 interpreter and isolated environments.
- The restricted environment could not resolve PyPI. Downloaded the pinned packages with approved network access, then proved the clean install could run offline using cached packages.
- A first V1 test run started before training finished. The rerun exposed Streamlit's three-second test timeout and a widget-order assumption. Increased the timeout and selected the cash input by label.
- DuckDB rejected the grouped month-end view when it used `GROUP BY ALL` with expanded columns. Switched to explicit grouping.
- The restricted localhost run did not become healthy. Verified the loopback-only deployment using approved local process access.
- Visual inspection identified stacked comparison bars that obscured model calibration and collections comparisons. Switched to line charts and recaptured the app.

## Scope of validation

The synthetic data generator deliberately shifts event propensity in the holdout period. The frozen champion understated the event rate despite a low score PSI. No production inference is warranted. The four collection backtest dates describe the simulated portfolio. The portfolio scenarios treat 90-day forward non-settlement as an illustrative default proxy. No live or customer data was used.

Local deployment and the public Streamlit Community Cloud deployment were verified. In a signed-out Chrome context, the simulator recalculated risk after a cash input changed and all four app views rendered without an exception. GitHub Actions passed on Linux and Windows for the initial public release. Docker execution remains unverified. Optional AI analyst work is outside the delivered release.
