"""Run locally with python -m streamlit run dashboard/app.py."""

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dashboard import filters
from dashboard.components import STYLE
from dashboard.data_service import warehouse
from dashboard.pages import business, models

PAGES = {
    "Executive Overview": business.overview,
    "Loan Approval Analysis": business.approvals,
    "Credit Score Analysis": business.credit,
    "Applicant Financial Analysis": business.financial,
    "Data Quality and Statistical Analysis": business.quality,
    "Machine Learning Performance": models.performance,
    "Explainability and Fairness": models.explain,
    "Educational Model Simulator": models.simulator,
}


def main():
    st.html(STYLE)
    with st.sidebar:
        st.html(
            '<div class="kicker" style="color:#6ce1ce">BANK LOAN ANALYSIS</div><div class="brand">Loan Intelligence</div>'
        )
        st.divider()
        name = st.radio(
            "Navigation", list(PAGES), label_visibility="collapsed", key="section"
        )
        st.divider()
        st.caption("Private workspace · Educational use")
        st.caption(
            "Historical decisions only. Never use these results to make lending decisions."
        )
    view = PAGES[name]
    live = view.__module__ == business.__name__
    scope = (
        "Application explorer"
        if live
        else "Synthetic lab"
        if view == models.simulator
        else "Frozen evaluation"
    )
    st.html(
        f'<div class="kicker">{scope} &nbsp; / &nbsp; {list(PAGES).index(name) + 1:02} of 08</div>'
    )
    st.title(name, anchor=False)
    if live:
        with st.container(horizontal=True, vertical_alignment="center"):
            st.button(
                "Reset filters", on_click=filters.reset, icon=":material/restart_alt:"
            )
            if st.button("Refresh", icon=":material/refresh:"):
                warehouse.clear()
        try:
            with st.spinner("Verifying warehouse and SQL totals..."):
                data = warehouse()
        except Exception:  # noqa: BLE001 - UI boundary must hide connection and artifact details
            st.error(
                "Verified warehouse unavailable. Check the local reader connection and reconciled files, then refresh."
            )
            return
        if data.empty:
            st.warning("No applications available. Check the warehouse snapshot.")
            return
        subset = filters.controls(data)
        if subset.empty:
            st.warning("No applications match. Reset filters or widen the selection.")
            return
        st.caption(
            f"{len(subset):,} of {len(data):,} applications · SQL totals verified · Amounts and terms in source units. Requests are not disbursements."
        )
        view(subset)
    else:
        st.caption(
            "Business filters do not apply. "
            + (
                "Fictional inputs in original units."
                if view == models.simulator
                else "Final holdout · 640 applications · Saved results only."
            )
        )
        try:
            view()
        except Exception:  # noqa: BLE001 - UI boundary must hide connection and artifact details
            st.error(
                "This view is unavailable. Check the verified local artifacts and environment. No substitute results are shown."
            )
    st.caption(
        "Labels may be rule-generated. Earlier exploration included the full dataset. Input timing and units are unverified. No external validation is available."
    )


st.set_page_config(
    page_title="Loan Intelligence",
    page_icon=":material/account_balance:",
    layout="wide",
    initial_sidebar_state="auto",
)
st.navigation([st.Page(main, title="Loan Intelligence")], position="hidden").run()
