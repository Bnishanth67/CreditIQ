import duckdb
import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest
from data import OUTPUT
from portfolio import history, km, loss, portfolio, survival


def test_kaplan_meier_tied_censoring():
    curve = km([1, 2, 2, 3], [1, 1, 0, 1])
    np.testing.assert_allclose(survival(curve, [0, 1, 2, 3]), [1, .75, .5, 0])


def test_portfolio_sql_and_stress():
    book = portfolio()
    with duckdb.connect(str(OUTPUT / "credit.duckdb"), read_only=True) as connection:
        history(connection)
        n, keys, minimum = connection.sql("""
            SELECT count(*), count(DISTINCT (application_id, mob)), min(balance)
            FROM loan_month
        """).fetchone()
        assert n == keys and minimum == 0
        exposure, open_count = connection.sql("""
            SELECT sum(balance), count(*) FILTER (WHERE balance > 0)
            FROM loan_month WHERE month_end = '2025-12-31'
        """).fetchone()
        roll_count = connection.sql("""
            SELECT count(*) FROM (
                SELECT state, lead(mob) OVER (PARTITION BY application_id ORDER BY mob)-mob AS step
                FROM loan_month
            ) WHERE state <> 'Paid' AND step=1
        """).fetchone()[0]
        vintage = connection.sql("""
            SELECT count(*), count(*) FILTER (WHERE state IN ('30-59','60+'))
            FROM loan_month WHERE date_trunc('month',applied_at)='2024-01-01' AND mob=3
        """).fetchone()
    vintages = book["vintages"]
    displayed = vintages.loc[vintages.vintage.eq(pd.Timestamp("2024-01-01"))
                             & vintages.mob.eq(3)].iloc[0]
    assert (displayed.loans, displayed.delinquent) == vintage
    assert book["roll_counts"].to_numpy().sum() == roll_count
    np.testing.assert_allclose(book["roll_rates"].sum(axis=1), 1)
    np.testing.assert_allclose(book["exposure"].principal.sum(), exposure)
    assert len(book["exposure"]) == open_count
    short, middle, long = book["forecast"].values()
    assert 0 < short < middle < long < exposure
    assert 0 < loss(exposure, long, 1, .45) < loss(exposure, long, 2, .45) < exposure
    cash = book["cash_backtest"]
    assert abs(cash.predicted-cash.actual).sum()/cash.actual.sum() < .15


def test_portfolio_ui_matches_snapshot():
    book = portfolio()
    app = AppTest.from_file("app.py", default_timeout=30).run()
    app.sidebar.radio[0].set_value("Portfolio monitoring").run()
    assert not app.exception
    assert app.metric[0].value == f"${book['exposure'].principal.sum():,.0f}"
    app.sidebar.radio[0].set_value("Cash flow and stress").run()
    assert not app.exception
    assert app.metric[0].value == f"${book['forecast'][30]:,.0f}"
    initial = app.metric[-1].value
    app.slider[0].set_value(4.0).run()
    assert not app.exception and app.metric[-1].value != initial
