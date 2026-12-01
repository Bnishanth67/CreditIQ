import streamlit as st
from data import CUTOFF
from portfolio import loss, portfolio


@st.cache_data
def load_portfolio():
    return portfolio()


def show(screen):
    book = load_portfolio()
    exposure = book["exposure"].principal.sum()
    st.caption(f"Portfolio snapshot at opening on {CUTOFF:%b %d, %Y} · USD")
    if screen == "Portfolio monitoring":
        st.header("Portfolio monitoring")
        a, b, c = st.columns(3)
        a.metric("Outstanding principal", f"${exposure:,.0f}")
        b.metric("Open obligations", f"{len(book['exposure']):,}")
        c.metric("Top 10 contractor share", f"{book['concentration'].sum()/exposure:.1%}")
        st.subheader("Largest general contractor exposures")
        st.bar_chart(book["concentration"].rename(index=lambda item: f"GC-{item:03d}"))
        st.subheader("30+ days past due by origination month")
        vintage = book["vintages"].assign(rate=lambda v: v.delinquent/v.loans)
        vintage["vintage"] = vintage.vintage.dt.strftime("%Y-%m")
        st.caption("Denominator includes paid loans. Rows under 20 loans are suppressed.")
        st.dataframe(vintage.pivot(index="vintage", columns="mob", values="rate").round(4))
        st.subheader("Consecutive month-end transitions")
        st.caption("Each row gives the share of previously open loans that moved to each next state.")
        st.dataframe(book["roll_rates"].round(4))
        with st.expander("Transition counts"):
            st.dataframe(book["roll_counts"].astype(int))
    else:
        st.header("Cash flow and stress")
        columns = st.columns(3)
        for column, (days, value) in zip(columns, book["forecast"].items()):
            column.metric(f"{days}-day expected collections", f"${value:,.0f}")
        st.caption("Forecast covers the open book at the fixed snapshot. Collections are counted when posted. It excludes new originations.")
        st.subheader("Payment timing by contractor segment")
        st.caption(f"Kaplan–Meier probability of remaining unpaid. {book['censored']:,} observations were right-censored at fit.")
        st.line_chart(book["curve"])
        st.subheader("30-day collections backtest")
        st.line_chart(book["cash_backtest"], y_label="USD")
        st.dataframe(book["cash_backtest"].round())
        st.subheader("Illustrative expected loss")
        st.caption("Uses 90-day forward non-settlement as a proxy for default. Exposure is current principal. Adjustments apply to book-level non-settlement odds.")
        a, b = st.columns(2)
        multiplier = a.slider("Stress odds multiplier", 1.0, 8.0, 2.0, .25)
        lgd = b.slider("Loss given non-settlement", 0.0, 1.0, .45, .05)
        base = loss(exposure, book["forecast"][90], 1, lgd)
        stressed = loss(exposure, book["forecast"][90], multiplier, lgd)
        a.metric("Base illustrative loss", f"${base:,.0f}")
        b.metric("Stressed illustrative loss", f"${stressed:,.0f}", f"+${stressed-base:,.0f}",
                 delta_color="inverse")
