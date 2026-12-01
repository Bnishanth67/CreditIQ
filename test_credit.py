import json
import joblib
import duckdb
import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest
from chaid import CHAID, stirling
from data import CUTOFF, OUTPUT, generate, snapshot
from train import PERIODS, cohort, explain, metrics


def test_chaid_three_way_and_merge():
    values = ["a", "b", "c", "d"]
    frame = pd.DataFrame({"x": np.repeat(values, 500)})
    y = np.concatenate([np.r_[np.ones(n), np.zeros(500-n)] for n in [20, 20, 200, 450]])
    model = CHAID().fit(frame, y)
    assert stirling(4, 3) == 6
    assert len(model.tree["children"]) == 3
    assert model.predict(pd.DataFrame({"x": ["a", "b"]}))[0] == model.predict(
        pd.DataFrame({"x": ["a", "b"]}))[1]


def test_data_reproduction_and_leakage():
    with duckdb.connect() as connection:
        generate(connection, n=500)
        original = snapshot(connection)
        fingerprints = {}
        for name in ["borrowers", "projects", "contractors", "applications", "transactions", "repayments"]:
            fingerprints[name] = connection.sql(f"SELECT bit_xor(hash(COLUMNS(*))) FROM {name}").fetchone()
        generate(connection, n=500)
        for name, fingerprint in fingerprints.items():
            assert fingerprint == connection.sql(f"SELECT bit_xor(hash(COLUMNS(*))) FROM {name}").fetchone()
        connection.execute("""
            INSERT INTO transactions
            SELECT application_id, applied_at - INTERVAL 1 DAY, applied_at + INTERVAL 1 DAY,
                   999999999 FROM applications
            UNION ALL
            SELECT application_id, applied_at + INTERVAL 1 DAY, applied_at + INTERVAL 1 DAY,
                   999999999 FROM applications
        """)
        pd.testing.assert_frame_equal(original, snapshot(connection))
        assert original.loc[original.label_at.gt(CUTOFF), "bad"].isna().all()
        assert original.loc[original.label_at.le(CUTOFF), "bad"].notna().all()


def test_holdout_reconciliation_and_explanations():
    report = json.loads((OUTPUT / "report.json").read_text())
    with duckdb.connect(str(OUTPUT / "credit.duckdb"), read_only=True) as connection:
        frame = snapshot(connection)
    test = cohort(frame, "test")
    predictions = pd.read_csv(OUTPUT / "holdout.csv")
    np.testing.assert_array_equal(predictions.application_id, test.application_id)
    np.testing.assert_array_equal(predictions.bad, test.bad)
    cohorts = [cohort(frame, name) for name in PERIODS]
    for earlier, later in zip(cohorts, cohorts[1:]):
        assert earlier.label_at.max() < later.applied_at.min()
    for name, summary in report["holdout"].items():
        for key, value in metrics(test.bad, predictions[name]).items():
            np.testing.assert_allclose(value, summary[key], atol=1e-12)
    champion = min(report["selection"], key=lambda name: report["selection"][name]["brier"])
    assert report["champion"] == champion
    assert report["holdout"][champion]["auc"] > .6
    assert report["holdout"][champion]["brier"] < report["baseline_brier"]
    explain(joblib.load(OUTPUT / "models.joblib"), test)


def test_ui():
    app = AppTest.from_file("app.py", default_timeout=30).run()
    assert not app.exception
    assert len(app.metric) == 3
    initial = app.metric[0].value
    next(widget for widget in app.number_input if widget.label.startswith("90-day observed inflows")).set_value(10000).run()
    assert not app.exception and app.metric[0].value != initial
    app.sidebar.radio[0].set_value("Model validation").run()
    assert not app.exception
    report = json.loads((OUTPUT / "report.json").read_text())
    assert app.dataframe[0].value.loc[report["champion"], "auc"] == round(
        report["holdout"][report["champion"]]["auc"], 4)
