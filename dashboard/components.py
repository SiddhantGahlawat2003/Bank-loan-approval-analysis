"""Shared dashboard presentation and accessible table controls."""

from html import escape
from math import ceil

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

TEAL = "#007D75"
NAVY = "#1D4167"
ORANGE = "#B9512B"
COLORS = [TEAL, ORANGE, NAVY, "#8064A2"]

STYLE = """<style>
[data-testid=stMainBlockContainer]{padding:3.9rem 3.4% 2rem;max-width:1590px}
[data-testid=stSidebar] [data-testid=stSidebarUserContent]{padding:1.1rem 1rem}
[data-testid=stSidebar] [role=radiogroup]{gap:4px}
[data-testid=stSidebar] [role=radiogroup] label{padding:9px 8px;border-radius:7px;margin:0;width:100%}
[data-testid=stSidebar] [role=radiogroup] label:has(input:checked){background:#204865;box-shadow:inset 3px 0 #53ddc3}
[data-testid=stSidebar] [role=radiogroup] label:hover{background:#193b56}
[data-testid=stSidebar] [role=radiogroup] p{font-size:14px;line-height:1.35}
[data-testid=stSidebar] [role=radiogroup] label>div:first-child{width:12px;height:12px}
[data-testid=stVerticalBlock]{gap:.76rem}
[data-testid=stVerticalBlockBorderWrapper], [data-testid=stExpander] details {background:#fff}
[data-testid=stExpander] details{border:1px solid #d7e3eb;border-radius:10px}
[data-testid=stHeader]{background:#F2F6FA;height:3rem}
[data-testid=stMain] h1{font-size:clamp(1.45rem,2.4vw,2rem);letter-spacing:-.035em;padding:0 0 .25rem}
[data-testid=stMain] h3{font-size:1.03rem;padding:0;letter-spacing:-.01em}
.brand{font-size:21px;font-weight:740;line-height:1.25;letter-spacing:-.45px}
.kicker{font-weight:740;color:#00685f;font-size:11px;letter-spacing:1.6px;text-transform:uppercase}
.tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
.tile{border:1px solid #d7e3eb;border-radius:12px;background:white;padding:15px 16px;min-width:0}
.tile small{color:#435c70;font-size:13px;font-weight:550;display:block}
.tile strong{display:block;font-size:clamp(19px,2vw,30px);letter-spacing:-.6px;line-height:1.4}
.tile:first-child{background:#11334f;border-color:#11334f;color:white}
.tile:first-child small{color:#cdece9}
div[class*='st-key-panel']{background:white;border:1px solid #d7e3eb;border-radius:12px;padding:15px 16px}
@media(max-width:1060px){.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:800px){[data-testid=stMainBlockContainer]{padding:3.5rem 1rem 2rem}
[data-testid=stMain] [data-testid=stHorizontalBlock]{flex-wrap:wrap}
[data-testid=stMain] [data-testid=stColumn]{min-width:min(100%,310px)}
.tile{padding:10px}.tiles{gap:8px}.tile small{font-size:12px}
div[class*='st-key-panel']{padding:12px}}
</style>"""


def compact(number):
    if pd.isna(number):
        return "—"
    for scale, suffix in [(1e9, "B"), (1e6, "M"), (1e3, "K")]:
        if abs(number) >= scale:
            return f"{number / scale:.2f}{suffix}"
    return f"{number:,.0f}"


def pct(x):
    return "—" if pd.isna(x) else f"{x:.2%}"


def cards(*pairs):
    body = "".join(
        f"<div class='tile'><small>{escape(k)}</small><strong>{escape(str(v))}</strong></div>"
        for k, v in pairs
    )
    st.html(f"<div class='tiles'>{body}</div>")


def panel(name, title):
    box = st.container(key="panel_" + name)
    box.subheader(title, anchor=False)
    return box


def plot(fig, key, height=245):
    fig.update_layout(
        height=height,
        margin={"l": 6, "r": 12, "t": 12, "b": 6},
        paper_bgcolor="white",
        plot_bgcolor="white",
        colorway=COLORS,
        font={"color": NAVY, "size": 12},
        legend={"orientation": "h", "y": -0.17, "x": 0},
        hoverlabel={"bgcolor": "white", "font_color": NAVY},
        bargap=0.28,
    )
    fig.update_xaxes(automargin=True, showgrid=False)
    fig.update_yaxes(automargin=True, gridcolor="#e7eef4", zeroline=False)
    st.plotly_chart(
        fig,
        key=key,
        theme=None,
        width="stretch",
        config={"displayModeBar": False, "responsive": True},
    )


def decisions(d):
    counts = (
        d.groupby("loan_status").size().reindex(["Approved", "Rejected"], fill_value=0)
    )
    fig = go.Figure(
        go.Pie(
            labels=counts.index,
            values=counts.values,
            hole=0.72,
            sort=False,
            marker_colors=[TEAL, ORANGE],
            textinfo="none",
            hovertemplate="%{label}: %{value:,} (%{percent})<extra></extra>",
        )
    )
    fig.add_annotation(
        x=0.5,
        y=0.5,
        text=f"<b>{len(d):,}</b><br>applications",
        showarrow=False,
        font_size=16,
    )
    return fig


def profile(d, field):
    return (
        d.groupby(field, observed=True)
        .agg(
            Applications=("approved", "size"),
            Approved=("approved", "sum"),
            Rate=("approved", "mean"),
            Requested=("loan_amount", "sum"),
            Median=("loan_amount", "median"),
        )
        .reset_index()
    )


def rate_chart(d, field, key):
    t = profile(d, field)
    fig = go.Figure(
        go.Bar(
            x=t[field].astype(str).tolist(),
            y=t.Rate.tolist(),
            customdata=t.Applications.tolist(),
            marker_color=TEAL,
            hovertemplate="%{x} · %{y:.2%}<br>%{customdata:,} applications<extra></extra>",
        )
    )
    fig.update_xaxes(type="category")
    fig.update_yaxes(tickformat=".0%", range=[0, 1.06])
    plot(fig, key)


def search_table(data, query, by, descending):
    if query.strip():
        found = (
            data.astype(str)
            .apply(lambda s: s.str.contains(query.strip(), case=False, regex=False))
            .any(axis=1)
        )
        data = data.loc[found]
    return data.sort_values(by, ascending=not descending, kind="stable")


def download_bytes(frame, state):
    """Reuse only the last exact table within this session, including row order."""
    previous = state.get("_last_download")
    if previous is not None and frame.equals(previous[0]):
        return previous[1]
    payload = frame.to_csv(index=False).encode("utf-8-sig")
    state["_last_download"] = (frame.copy(deep=True), payload)
    return payload


def table(data, key, title):
    with panel(key, title):
        prefix = "grid_" + key
        cols = st.columns([2, 1.3, 1])
        q = cols[0].text_input(
            "Search", key=prefix + "_q", placeholder="Search all columns", max_chars=80
        )
        by = cols[1].selectbox("Sort by", data.columns, key=prefix + "_sort")
        direction = cols[2].selectbox(
            "Order", ["Ascending", "Descending"], key=prefix + "_order"
        )
        found = search_table(data, q, by, direction == "Descending")
        if found.empty:
            st.info("No matching rows. Clear the search or adjust filters.")
            return
        n = 10
        pages = ceil(len(found) / n)
        page_key = prefix + "_page"
        signature = (q, by, direction, len(found))
        if st.session_state.get(prefix + "_last") != signature:
            st.session_state[page_key] = 1
            st.session_state[prefix + "_last"] = signature
        with st.container(horizontal=True, vertical_alignment="center"):
            page = st.number_input(
                "Page",
                1,
                pages,
                key=page_key,
                width=112,
                label_visibility="collapsed",
                disabled=pages == 1,
            )
            st.caption(f"of {pages:,} pages · {len(found):,} rows")
            st.download_button(
                "Download CSV",
                download_bytes(found, st.session_state),
                file_name=f"{key}.csv",
                mime="text/csv",
                key=prefix + "_csv",
                on_click="ignore",
                icon=":material/download:",
            )
        st.dataframe(
            found.iloc[(page - 1) * n : page * n], hide_index=True, width="stretch"
        )
