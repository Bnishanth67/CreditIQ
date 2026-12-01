import json
import joblib
import pandas as pd
import streamlit as st
from data import OUTPUT
from train import build, explain, predict
from portfolio_ui import show

st.set_page_config(page_title="CreditIQ", layout="wide", page_icon="📊")


@st.cache_resource(show_spinner="Preparing the synthetic credit portfolio…")
def load():
    required = ["models.joblib", "report.json", "credit.duckdb"]
    if not all((OUTPUT / name).is_file() for name in required):
        build()
    return (joblib.load(OUTPUT / "models.joblib"),
            json.loads((OUTPUT / "report.json").read_text(encoding="utf-8")))


def decision(pd90, amount):
    if pd90 < .10:
        return "A · standard review", amount
    if pd90 < .20:
        return "B · reduced advance", amount*.70
    if pd90 < .30:
        return "C · manual review", amount*.40
    return "D · decline in simulation", 0.0


bundle, report = load()
st.title("CreditIQ")
st.caption("Construction working capital · Independent portfolio project · Synthetic data")
screen = st.sidebar.radio("Workspace", ["Decision simulator", "Model validation", "Portfolio monitoring", "Cash flow and stress"])
champion = report["champion"]
if screen == "Decision simulator":
    st.header("Decision simulator")
    st.write("Estimate the chance that principal is still unpaid 90 days after origination.")
    a, b, c = st.columns(3)
    amount = a.number_input("Requested principal ($)", 1000, 500000, 35000, 1000)
    inflow = b.number_input("90-day observed inflows ($)", 0, 2000000, 58000, 1000)
    outflow = c.number_input("90-day observed outflows ($)", 0, 2000000, 44000, 1000)
    observations = a.number_input("Observed transactions", 0, 100, 11)
    segment = b.selectbox("General contractor segment", ["regional", "national", "local"])
    trade = c.selectbox("Borrower trade", ["electrical", "concrete", "mechanical", "finishes"])
    frame = pd.DataFrame([dict(inflow_ratio=inflow/amount, cost_ratio=outflow/max(inflow, 1),
                               observations=observations, segment=segment, trade=trade)])
    prob = predict(bundle, champion, frame)[0]
    tier, limit = decision(prob, amount)
    a.metric(f"90-day unpaid risk · {champion}", f"{prob:.1%}")
    b.metric("Illustrative tier", tier)
    c.metric("Illustrative limit", f"${limit:,.0f}")
    st.caption("Tier cutoffs are 10%, 20% and 30%. Advance rates are 100%, 70%, 40% and 0%.")
    if observations < 9 or observations > 12 or not .2 <= inflow/amount <= 8:
        st.warning("Inputs are outside typical synthetic training ranges.")
    st.subheader("Compare models")
    st.dataframe(pd.DataFrame({"90-day risk": {name: f"{predict(bundle, name, frame)[0]:.1%}"
                                             for name in bundle["models"]}}))
    st.subheader("XGBoost explanation")
    st.caption("Tree SHAP in raw log-odds before probability calibration. Contributions plus the base value reconstruct the raw margin.")
    contribution = explain(bundle, frame).iloc[0]
    st.caption(f"Base {contribution['Base value']:.3f} · Raw margin {contribution.sum():.3f}")
    st.bar_chart(contribution.drop("Base value").rename("Log-odds contribution"))
elif screen == "Model validation":
    st.header("Independent holdout")
    st.caption(f"Champion selected by validation Brier score: {champion}")
    summary = pd.DataFrame(report["holdout"]).T.drop(columns=["calibration", "backtest"])
    st.dataframe(summary.astype(float).round(4))
    st.write(f"Constant training-rate baseline Brier score: {report['baseline_brier']:.4f}")
    name = st.selectbox("Inspect model", list(bundle["models"]), index=list(bundle["models"]).index(champion))
    st.subheader("Calibration")
    bins = pd.DataFrame(report["holdout"][name]["calibration"]).set_index("bin")
    st.line_chart(bins[["predicted", "observed"]], y_label="Probability")
    st.dataframe(bins)
    st.subheader("Quarterly backtest")
    quarterly = pd.DataFrame(report["holdout"][name]["backtest"]).set_index("quarter")
    st.line_chart(quarterly[["auc", "ks"]])
    st.dataframe(quarterly)
else:
    show(screen)
