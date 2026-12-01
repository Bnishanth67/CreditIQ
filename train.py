import json
import joblib
import duckdb
import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.special import expit, logit
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score, roc_curve
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from chaid import CHAID
from data import CUTOFF, OUTPUT, FEATURES, NUMERIC, CATEGORICAL, generate, snapshot

PERIODS = {
    "train": ("2019-01-01", "2022-01-01", "2022-05-01"),
    "calibrate": ("2022-05-01", "2023-01-01", "2023-05-01"),
    "validation": ("2023-05-01", "2024-01-01", "2024-05-01"),
    "test": ("2024-05-01", "2025-09-29", str(CUTOFF.date())),
}


def cohort(frame, period):
    start, end, boundary = map(pd.Timestamp, PERIODS[period])
    return frame.loc[frame.applied_at.ge(start) & frame.applied_at.lt(end)
                     & frame.label_at.le(boundary) & frame.bad.notna()].copy()


def transform_chaid(frame, edges):
    result = frame[CATEGORICAL].copy()
    for column, breaks in edges.items():
        result[column] = np.digitize(frame[column], breaks).astype(str)
    return result


def raw_score(bundle, name, frame):
    if name == "CHAID":
        return logit(bundle["models"][name].predict(transform_chaid(frame, bundle["edges"])))
    values = bundle["encoder"].transform(frame[FEATURES])
    model = bundle["models"][name]
    if name == "XGBoost":
        return model.predict(values, output_margin=True)
    return model.decision_function(values)


def predict(bundle, name, frame):
    return bundle["calibration"][name].predict_proba(
        raw_score(bundle, name, frame).reshape(-1, 1))[:, 1]


def explain(bundle, frame):
    values = bundle["encoder"].transform(frame[FEATURES])
    model = bundle["models"]["XGBoost"].get_booster()
    contributions = model.predict(xgb.DMatrix(values), pred_contribs=True)
    np.testing.assert_allclose(contributions.sum(axis=1),
                               raw_score(bundle, "XGBoost", frame), atol=2e-5)
    names = bundle["encoder"].get_feature_names_out().tolist() + ["Base value"]
    return pd.DataFrame(contributions, columns=names)


def metrics(y, p):
    auc = roc_auc_score(y, p)
    fpr, tpr, _ = roc_curve(y, p)
    return dict(n=len(y), event_rate=float(np.mean(y)), mean_pd=float(np.mean(p)),
                auc=float(auc), gini=float(2*auc-1), ks=float(max(tpr-fpr)),
                brier=float(brier_score_loss(y, p)))


def psi(reference, current):
    breaks = np.r_[-np.inf, np.unique(np.quantile(reference, np.arange(.1, 1, .1))), np.inf]
    ref, obs = (np.histogram(p, breaks)[0]+.5 for p in (reference, current))
    ref, obs = ref/ref.sum(), obs/obs.sum()
    return float(np.sum((obs-ref)*np.log(obs/ref)))


def build():
    OUTPUT.mkdir(exist_ok=True)
    with duckdb.connect(str(OUTPUT / "credit.duckdb")) as connection:
        generate(connection)
        frame = snapshot(connection)
    fit, cal, val, test = (cohort(frame, period) for period in PERIODS)
    encoder = ColumnTransformer([("num", StandardScaler(), NUMERIC),
                                 ("category", OneHotEncoder(handle_unknown="ignore",
                                                            sparse_output=False), CATEGORICAL)])
    x, y = encoder.fit_transform(fit[FEATURES]), fit.bad.astype(int)
    edges = {column: np.unique(fit[column].quantile([.2, .4, .6, .8]))
             for column in NUMERIC}
    models = {
        "CHAID": CHAID().fit(transform_chaid(fit, edges), y),
        "Logistic": LogisticRegression(max_iter=1000).fit(x, y),
        "XGBoost": xgb.XGBClassifier(n_estimators=120, max_depth=3, learning_rate=.05,
                                     random_state=724, n_jobs=2).fit(x, y),
    }
    bundle = dict(encoder=encoder, edges=edges, models=models, calibration={})
    validation = {}
    for name in models:
        scores = raw_score(bundle, name, cal)
        bundle["calibration"][name] = LogisticRegression().fit(scores[:, None], cal.bad)
        validation[name] = metrics(val.bad, predict(bundle, name, val))
    champion = min(validation, key=lambda name: validation[name]["brier"])
    bundle["champion"] = champion
    report = dict(champion=champion, periods=PERIODS, selection=validation, holdout={},
                  baseline_brier=brier_score_loss(test.bad, np.full(len(test), y.mean())))
    predictions = test[["application_id", "applied_at", "bad"]].copy()
    for name in models:
        p = predict(bundle, name, test)
        predictions[name] = p
        stats = metrics(test.bad, p)
        stats["score_psi"] = psi(predict(bundle, name, fit), p)
        scored = test.assign(pd=p)
        scored["bin"] = pd.cut(p, np.linspace(0, 1, 11), include_lowest=True)
        stats["calibration"] = [
            dict(bin=str(interval), n=len(group), predicted=group.pd.mean(), observed=group.bad.mean())
            for interval, group in scored.groupby("bin", observed=True)]
        stats["backtest"] = [
            dict(quarter=str(quarter), **metrics(group.bad, group.pd))
            for quarter, group in scored.groupby(scored.applied_at.dt.to_period("Q"))]
        report["holdout"][name] = stats
    shap = explain(bundle, test)
    report["mean_absolute_shap_log_odds"] = shap.drop(columns="Base value").abs().mean().to_dict()
    report["cohort_counts"] = dict(zip(PERIODS, map(len, (fit, cal, val, test))))
    predictions.to_csv(OUTPUT / "holdout.csv", index=False)
    (OUTPUT / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    joblib.dump(bundle, OUTPUT / "models.joblib")
    print(f'{champion} selected on validation. Holdout: '
          + str({name: round(row["auc"], 4) for name, row in report["holdout"].items()}))


if __name__ == "__main__":
    build()
