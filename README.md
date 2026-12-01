# CreditIQ

CreditIQ is an independent portfolio project about short-term construction credit. It uses 12,000 synthetic applications to demonstrate point-in-time underwriting, model validation, payment timing and portfolio monitoring.

![CreditIQ decision simulator](screenshots/decision.png)

## Live demo

[Open CreditIQ in your browser](https://creditiq-construction.streamlit.app/). No account or installation is required.

## Run locally

Use Python 3.12. From this folder, create a virtual environment and install the pinned dependencies.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe train.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.headless true
```

On macOS or Linux, use `python3.12 -m venv .venv` and `.venv/bin/python` for the remaining commands. Open [the local app](http://127.0.0.1:8501) while Streamlit is running. The build writes the synthetic DuckDB, fitted model bundle, independent predictions and evaluation into `generated/`. No API key or external data is required.

### Five-minute walkthrough

1. In **Decision simulator**, lower 90-day inflows from $58,000 to $10,000. Compare how the three scores and the illustrative tier change. The XGBoost explanation uses log-odds.
2. In **Model validation**, compare aggregate ranking and calibration. The champion averages 21.5% risk against 28.5% observed in the independent cohort.
3. In **Portfolio monitoring**, trace outstanding principal, contractor concentration and consecutive month-end transitions.
4. In **Cash flow and stress**, compare the four historical cash forecasts with actual posted amounts, then move the odds multiplier and loss assumption.

## Results

| Independent holdout, 2,432 applications | AUC | KS | Brier |
| --- | ---: | ---: | ---: |
| CHAID | 0.7477 | 0.3840 | 0.1748 |
| Logistic regression | 0.7724 | 0.4110 | 0.1694 |
| XGBoost | 0.7792 | 0.4193 | 0.1665 |

Logistic regression is the simulator champion because it had the lowest Brier score on the earlier validation cohort. The constant training-rate baseline recorded 0.2076 Brier on holdout.

The synthetic December 2025 month-end book contains $39.81 million of principal across 1,067 open loans. The top ten general contractors account for 22.0% of that exposure. Four forward 30-day collection forecasts had a combined dollar-weighted absolute percentage error of 5.7%. Both credit and cash results depend on the synthetic data design.

## Deployment and verification

For the container configuration, run `docker build -t creditiq .` then `docker run --rm -p 127.0.0.1:8501:8501 creditiq`. The verified deployment used native Streamlit with Chrome on Windows. The Dockerfile and GitHub Actions workflow are included for future execution. The local smoke command below starts a fresh app, visits all four screens and writes screenshots.

```powershell
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe verify_local.py
```

Pass `--browser` with the path to an installed Chromium browser to skip browser download. The verification server shuts down afterward.

## Project notes

- [Case study](CASE_STUDY.md) covers the decision framing and the calibration finding.
- [Model cards](MODEL_CARDS.md) document evaluation, drift and model limits.
- [Data dictionary](DATA_DICTIONARY.md) defines the event clocks and portfolio terms.
- [Validation log](VALIDATION.md) records executed checks and deployment limits.
- [Screenshots](screenshots/) show the four app views.

Approval tiers, loss assumptions and collection forecasts are demonstrations. This project uses a single-settlement synthetic product and does not establish eligibility, fair lending, reserves or expected performance on real loans.
