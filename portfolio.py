import duckdb
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from data import CUTOFF, OUTPUT, ROOT


def km(duration, observed):
    """Kaplan–Meier product limit with events preceding ties in censoring."""
    d, e = np.asarray(duration), np.asarray(observed, dtype=bool)
    times = np.unique(d[e])
    factors = [1-((d == t) & e).sum()/(d >= t).sum() for t in times]
    return times, np.cumprod(factors)


def survival(curve, ages):
    times, values = curve
    return np.r_[1, values][np.searchsorted(times, ages, side="right")]


def history(connection):
    connection.execute("SET VARIABLE cutoff = ?", [CUTOFF.to_pydatetime()])
    connection.execute("CREATE OR REPLACE TEMP VIEW loan_month AS " +
                       (ROOT / "portfolio.sql").read_text(encoding="utf-8"))


def exposure_at(connection, date):
    return connection.execute("""
        SELECT a.application_id, a.applied_at, a.principal, p.gc_id, g.segment,
               date_diff('day', a.applied_at, ?) AS age
        FROM applications a JOIN projects p USING (project_id)
        JOIN contractors g USING (gc_id)
        WHERE a.applied_at < ?
          AND NOT EXISTS (SELECT 1 FROM repayments r
            WHERE r.application_id=a.application_id AND r.available_at < ?)
        ORDER BY a.application_id
    """, [date]*3).df()


def timing(connection):
    fit_asof = pd.Timestamp("2024-05-01")
    observations = connection.execute("""
        SELECT g.segment, date_diff('day',a.applied_at,coalesce(r.available_at,?)) AS duration,
               r.available_at IS NOT NULL AS observed
        FROM applications a JOIN projects p USING(project_id) JOIN contractors g USING(gc_id)
        LEFT JOIN repayments r ON a.application_id=r.application_id AND r.available_at < ?
        WHERE a.applied_at < ?
    """, [fit_asof]*3).df()
    curves = {segment: km(group.duration, group.observed)
              for segment, group in observations.groupby("segment")}
    age = np.arange(241)
    table = pd.DataFrame({s: survival(curve, age) for s, curve in curves.items()},
                         index=pd.Index(age, name="Days since origination"))
    return curves, table, int((~observations.observed).sum())


def forecast(positions, curves, days):
    expected = 0.
    for segment, group in positions.groupby("segment"):
        curve = curves[segment]
        # As-of snapshots exclude postings at midnight on the as-of date.
        s0 = survival(curve, group.age-1)
        s1 = survival(curve, group.age+days-1)
        conditional = 1 - np.divide(s1, s0, out=np.ones_like(s0), where=s0 > 0)
        expected += np.dot(conditional, group.principal)
    return expected


def portfolio():
    with duckdb.connect(str(OUTPUT / "credit.duckdb"), read_only=True) as connection:
        history(connection)
        current = exposure_at(connection, CUTOFF)
        vintages = connection.sql("""
            SELECT CAST(date_trunc('month',applied_at) AS DATE) AS vintage, mob,
                   count(*) AS loans, sum(principal) AS originated,
                   count(*) FILTER (WHERE state IN ('30-59','60+')) AS delinquent,
                   sum(balance) AS balance
            FROM loan_month GROUP BY 1,2 HAVING count(*) >= 20
            ORDER BY 1,2
        """).df()
        rolls = connection.sql("""
            SELECT l.state AS prior_state, r.state AS next_state, count(*) AS loans
            FROM loan_month l JOIN loan_month r ON l.application_id=r.application_id
                AND r.mob=l.mob+1
            WHERE l.state <> 'Paid'
            GROUP BY 1,2 ORDER BY 1,2
        """).df()
        roll_matrix = rolls.pivot(index="prior_state", columns="next_state", values="loans").fillna(0)
        rates = roll_matrix.div(roll_matrix.sum(axis=1), axis=0)
        concentration = current.groupby("gc_id").principal.sum().nlargest(10).rename("Principal")
        curves, curve_table, censored = timing(connection)
        backtest = []
        for day in ["2025-01-01", "2025-04-01", "2025-07-01", "2025-10-01"]:
            date = pd.Timestamp(day)
            end = date + pd.Timedelta(days=30)
            book = exposure_at(connection, date)
            actual = connection.execute("""
                SELECT coalesce(sum(r.amount),0) FROM repayments r JOIN applications a
                    USING(application_id)
                WHERE a.applied_at < ? AND r.available_at >= ? AND r.available_at < ?
            """, [date, date, end]).fetchone()[0]
            backtest.append(dict(as_of=day, predicted=forecast(book, curves, 30), actual=actual))
        return dict(exposure=current, concentration=concentration, vintages=vintages,
                    roll_counts=roll_matrix, roll_rates=rates, curve=curve_table, censored=censored,
                    forecast={days: forecast(current, curves, days) for days in [30, 60, 90]},
                    cash_backtest=pd.DataFrame(backtest).set_index("as_of"))


def loss(exposure, predicted, multiplier, lgd):
    # One book-level non-settlement odds derived from dollar-weighted cash forecast.
    probability = np.clip(1-predicted/exposure, 1e-8, 1-1e-8)
    stressed = expit(logit(probability) + np.log(multiplier))
    return float(exposure * stressed * lgd)
