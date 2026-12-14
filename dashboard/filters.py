"""Cross-page filter state, kept separate from frozen evaluation."""

import streamlit as st

CATEGORIES = {
    "loan_status": "Status",
    "education": "Education",
    "self_employed": "Self-employed",
    "loan_term": "Term",
    "no_of_dependents": "Dependents",
}
RANGES = {
    "cibil_score": "Credit score",
    "income_annum": "Annual income",
    "loan_amount": "Requested amount",
}


def subset(data, state):
    keep = data.loan_id.notna()
    for k in CATEGORIES:
        if state.get(k):
            keep &= data[k].isin(state[k])
    for k in RANGES:
        if k in state:
            lo, hi = state[k]
            if lo > hi:
                raise ValueError("Invalid interval")
            keep &= data[k].between(lo, hi)
    return data.loc[keep]


def reset():
    st.session_state["selection"] = {}
    for key in list(st.session_state):
        if key.startswith(("filter_", "grid_")):
            del st.session_state[key]


def controls(data):
    state = st.session_state.setdefault("selection", {})
    with st.expander("Application filters", expanded=False):
        cols = st.columns(3)
        for i, (key, label) in enumerate(RANGES.items()):
            limits = int(data[key].min()), int(data[key].max())
            with cols[i]:
                state[key] = st.slider(
                    label,
                    *limits,
                    value=state.get(key, limits),
                    step=1 if i == 0 else 100000,
                    key="filter_" + key,
                )
        for col, (key, label) in zip(st.columns(5), CATEGORIES.items(), strict=True):
            with col:
                state[key] = st.multiselect(
                    label,
                    sorted(data[key].unique().tolist()),
                    default=state.get(key, []),
                    placeholder="All",
                    key="filter_" + key,
                )
        st.caption(
            "Ranges include both endpoints. Empty category selections include every value."
        )
    return subset(data, state)
