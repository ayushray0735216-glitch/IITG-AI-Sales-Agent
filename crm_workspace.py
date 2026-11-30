
"""Shared presentation for the authenticated CRM workspace."""

from hashlib import sha256
from html import escape
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

import pandas as pd
import streamlit as st

from crm_storage import lead_cell, _lead_key
from sharngon_brand import LOGO, render_brand_header

BRAND_VERSION = "2026-11-30-dashboard-v1"


NAVIGATION = (
    ("Workspace", (
        ("overview", "Overview", "space_dashboard"),
        ("leads", "Leads", "group"),
        ("prospects", "Find prospects", "person_search"),
        ("inbox", "Inbox", "inbox"),
        ("campaigns", "Campaigns", "campaign"),
        ("reports", "Reports", "bar_chart"),
    )),
    ("Communications", (
        ("chat", "Chat history", "forum"),
        ("calls", "Scheduled calls", "call"),
        ("follow-ups", "Follow-up controls", "schedule_send"),
    )),
    ("Administration", (
        ("knowledge", "Knowledge center", "menu_book"),
        ("settings", "Restore CRM data", "settings_backup_restore"),
    )),
)
PAGES = {page for _, links in NAVIGATION for page, _, _ in links}


def workspace_url(page, **params):
    return "?" + urlencode({"mode": "developer", "page": page, **params})


def open_workspace_page(page, **params):
    st.query_params.from_dict({"mode": "developer", "page": page, **params})
    st.rerun()


def go_to_url(url):
    params = dict(parse_qsl(url.removeprefix("?")))
    params.pop("mode", None)
    open_workspace_page(**params)


def lead_link_key(row):
    return sha256(_lead_key(row).encode("utf-8")).hexdigest()[:24]


def render_global_search(leads):
    if st.session_state.pop("crm_clear_global_search", False):
        st.session_state.pop("crm_global_search", None)
    search = st.text_input(
        "Search CRM", placeholder="Search leads by name, email, phone, or company",
        key="crm_global_search",
    ).strip()
    if not search:
        return
    terms = search.casefold().split()
    digits = "".join(char for char in search if char.isdigit())
    found = 0
    with st.container(border=True):
        for lead in leads:
            searchable = " ".join(lead_cell(lead.get(field)) for field in (
                "Name", "Contact Name", "Email", "Phone", "WhatsApp Number", "Company", "Visitor ID",
            )).casefold()
            numbers = ["".join(char for char in lead_cell(lead.get(field)) if char.isdigit())
                       for field in ("Phone", "WhatsApp Number")]
            if not (all(term in searchable for term in terms)
                    or len(digits) >= 3 and not any(char.isalpha() for char in search)
                    and any(digits in number for number in numbers)):
                continue
            name = lead_cell(lead.get("Contact Name")) or lead_cell(lead.get("Name")) or "Lead"
            label = " · ".join(filter(None, (name, lead_cell(lead.get("Company")), lead_cell(lead.get("Email")))))
            if st.button(label, key=f"crm_search_result_{found}", icon=":material/person_search:"):
                st.session_state["crm_clear_global_search"] = True
                open_workspace_page("leads", lead=lead_link_key(lead))
            found += 1
            if found == 10:
                st.caption("Showing the first 10 matches. Refine your search for more specific results.")
                break
        if not found:
            st.caption("No matching leads.")


def render_work_queue(groups):
    with st.container(border=True, key="crm_work_queue"):
        st.markdown("#### Today's work queue")
        shown = 0
        for title, items, _empty, browse_url in groups:
            for index, (label, detail, url) in enumerate(items[:3]):
                if shown == 6:
                    break
                with st.container(key=f"crm_queue_row_{shown}", horizontal=True, vertical_alignment="center"):
                    st.badge(title, color="orange" if title == "Send issues" else "blue")
                    with st.container():
                        st.markdown(f"**{escape(label)}**")
                        st.caption(detail)
                    if st.button("Open", key=f"queue_{title}_{index}_{url}"):
                        go_to_url(url)
                shown += 1
            if shown == 6:
                break
        if not shown:
            st.info("You're all caught up. New messages, follow-ups and calls will appear here.")
        if st.button("View all leads", key="crm_queue_view_all", icon=":material/arrow_forward:"):
            open_workspace_page("leads")


def _icon(name):
    return f'<span class="crm-symbol" aria-hidden="true">{name}</span>'


def render_workspace_sidebar(active_page):
    st.html(Path(__file__).with_suffix(".css"))
    with st.sidebar, st.container(key="crm_nav_actions"):
        with st.container(key="crm_sidebar_brand", horizontal=True, vertical_alignment="center"):
            st.image(str(LOGO), width=54)
            st.html('<div class="crm-brand-title"><strong>Sharngon</strong><small>Developer Console</small></div>')
        for title, links in NAVIGATION:
            st.html(f'<div class="crm-nav-group"><p>{escape(title)}</p></div>')
            for page, label, icon in links:
                if st.button(label, icon=f":material/{icon}:", width="stretch", key=f"crm_nav_{page}",
                             type="primary" if page == active_page else "secondary"):
                    open_workspace_page(page)


def render_workspace_header():
    st.html('<div class="crm-page-heading"><span class="crm-symbol">home</span><div><h2>Overview</h2><p>Sales workspace · Leads, conversations, and analytics</p></div></div>')
    render_brand_header("overview")
    st.html('<div class="crm-brand-attribution">IIT Guwahati<br>Centre for Educational Technology</div>')


def render_workspace_metrics(total, overview, conversations, activity):
    metrics = (
        ("Total leads", total, workspace_url("leads"), "group", "blue"),
        ("Follow-ups due", overview["follow_ups_due"], workspace_url("leads", view="due"), "event_upcoming", "amber"),
        ("Chat messages", conversations, workspace_url("chat"), "forum", "violet"),
        ("Sales activities", activity, workspace_url("reports"), "monitoring", "teal"),
    )
    for column, (label, value, url, icon, color) in zip(st.columns(4), metrics):
        with column, st.container(key=f"crm_overview_metric_{color}"):
            st.html(
                f'<div class="crm-metric crm-{color}"><span class="crm-metric-icon">{_icon(icon)}</span>'
                f'<span class="crm-metric-value">{value:,}</span></div>'
            )
            if st.button(label, key=f"crm_metric_{color}", width="stretch"):
                go_to_url(url)


def render_pipeline(leads):
    with st.container(border=True, key="crm_pipeline_card"):
        st.markdown("#### Lead pipeline")
        if leads.empty:
            st.caption("Lead stages will appear when leads are added.")
            return
        statuses = leads.get("Status", pd.Series("", index=leads.index)).fillna("").astype(str).str.strip()
        statuses = statuses.replace("", "Not recorded")
        counts = statuses.value_counts().head(5)
        largest = max(int(counts.iloc[0]), 1)
        for index, (label, count) in enumerate(counts.items()):
            width = max(12, round(int(count) / largest * 100))
            st.html(
                '<div class="crm-pipeline-row">'
                f'<span>{escape(label)}</span><div class="crm-pipeline-track"><i style="width:{width}%"></i></div>'
                f'<strong>{int(count):,}</strong></div>'
            )
        if st.button("View lead report", key="crm_pipeline_report", icon=":material/arrow_forward:"):
            open_workspace_page("reports")


def render_activity_trend(activity, conversations):
    with st.container(border=True, key="crm_activity_trend_card"):
        st.markdown("#### Lead activity trend")
        days = pd.date_range(end=pd.Timestamp.now().normalize(), periods=7)
        trend = pd.DataFrame(index=days)
        for label, frame in (("Sales activities", activity), ("Conversations", conversations)):
            if frame.empty or "timestamp" not in frame:
                trend[label] = 0
                continue
            dates = pd.to_datetime(frame["timestamp"], errors="coerce", utc=True).dt.tz_convert(None).dt.normalize()
            trend[label] = dates.value_counts().reindex(days, fill_value=0).astype(int)
        st.line_chart(trend, height=230, x_label="Last 7 days", y_label="Records")
        st.caption("Recorded CRM activity and chat messages in the last seven days.")


def render_recent_activities(activity):
    with st.container(border=True, key="crm_recent_activity_card"):
        st.markdown("#### Recent activities")
        if activity.empty:
            st.caption("Recorded sales actions will appear here.")
            return
        rows = activity.copy()
        if "timestamp" in rows:
            rows = rows.sort_values("timestamp", ascending=False)
        for _, row in rows.head(5).iterrows():
            action = str(row.get("action", "") or "Sales activity").strip()
            lead = str(row.get("lead", "") or "Lead").strip()
            when = str(row.get("timestamp", "") or "").strip()
            st.html(
                '<div class="crm-recent-row"><span class="crm-symbol">check_circle</span><div>'
                f'<strong>{escape(action)}</strong><small>{escape(lead)}</small></div>'
                f'<time>{escape(when[:16])}</time></div>'
            )
        if st.button("View all activity", key="crm_recent_view_all", icon=":material/arrow_forward:"):
            open_workspace_page("reports")


def render_section_header(anchor, title, icon, tone="blue"):
    st.html(
        f'<div id="{anchor}" class="crm-section-heading crm-{tone}">'
        f'<span class="crm-section-icon">{_icon(icon)}</span><h2>{escape(title)}</h2></div>'
    )


