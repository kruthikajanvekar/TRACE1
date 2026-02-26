"""Streamlit frontend for Web Monitor."""

import os
from datetime import datetime
from urllib.parse import quote_plus, urlparse

import requests
import streamlit as st

API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000/api")

st.set_page_config(page_title="Web Monitor", page_icon="🔍", layout="wide")
st.title("🔍 Web Monitor + Summary")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def api_get(path: str):
    """GET request to backend."""
    try:
        resp = requests.get(f"{API_BASE}{path}", timeout=60)
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as exc:
        st.error(f"API error: {exc}")
        return None


def api_post(path: str, json_body: dict | None = None):
    """POST request to backend."""
    try:
        resp = requests.post(f"{API_BASE}{path}", json=json_body, timeout=120)
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as exc:
        st.error(f"API error: {exc}")
        return None


def api_delete(path: str):
    """DELETE request to backend."""
    try:
        resp = requests.delete(f"{API_BASE}{path}", timeout=30)
        if resp.status_code == 204:
            return True
        resp.raise_for_status()
        return True
    except requests.RequestException as exc:
        st.error(f"API error: {exc}")
        return False


def is_valid_http_url(value: str) -> bool:
    """Basic frontend URL validation to catch obvious wrong input."""
    parsed = urlparse(value.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def render_health_panel() -> None:
    """Render API/DB/LLM health information."""
    health = api_get("/health")
    if not health:
        st.error("Unable to read backend status.")
        return

    status_value = health.get("status", "unknown")
    if status_value == "healthy":
        color = "green"
    elif status_value == "degraded":
        color = "orange"
    else:
        color = "red"

    st.markdown(f"**Overall status:** :{color}[{status_value}]")
    st.markdown(f"**Backend/API:** {'OK' if health else 'Unavailable'}")
    st.markdown(f"**Database:** {'OK' if health.get('database') else 'Down'}")
    st.markdown(f"**LLM connection:** {'OK' if health.get('llm') else 'Down'}")


def format_snippet_ids(added_snippets: str, max_items: int = 12) -> str:
    """Format snippet evidence as numbered IDs used by summary citations."""
    lines = [line.strip() for line in added_snippets.splitlines() if line.strip()]
    return "\n".join(f"S{idx}. {line}" for idx, line in enumerate(lines[:max_items], start=1))


# ---------------------------------------------------------------------------
# Sidebar – Health check
# ---------------------------------------------------------------------------

with st.sidebar:
    st.header("System Health")
    if st.button("Check Health"):
        render_health_panel()

# ---------------------------------------------------------------------------
# Tab layout
# ---------------------------------------------------------------------------

tab_home, tab_projects, tab_monitor, tab_history, tab_status = st.tabs(
    ["Home", "Projects & Links", "Monitor", "History", "Status"]
)


def _parse_wayback_ts(ts: str) -> datetime | None:
    """Convert Wayback timestamp to datetime."""
    if len(ts) != 14 or not ts.isdigit():
        return None
    return datetime.strptime(ts, "%Y%m%d%H%M%S")


def _pick_snapshot_for_date(
    snapshots: list[dict],
    selected_date,
    prefer_latest: bool,
) -> dict | None:
    """Pick a snapshot entry nearest to selected date from loaded snapshots."""
    candidates: list[tuple[datetime, dict]] = []
    for snap in snapshots:
        dt = _parse_wayback_ts(snap.get("timestamp", ""))
        if dt is None:
            continue
        if dt.date() == selected_date:
            candidates.append((dt, snap))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    return candidates[-1][1] if prefer_latest else candidates[0][1]


def render_wayback_compare_for_url(url: str, state_prefix: str) -> None:
    """Render Wayback snapshot load + date compare UI for one URL."""
    state_url_key = f"{state_prefix}_url"
    state_snapshots_key = f"{state_prefix}_snapshots"

    if st.session_state.get(state_url_key) != url:
        st.session_state[state_url_key] = url
        st.session_state[state_snapshots_key] = []

    with st.form(f"{state_prefix}_load_form"):
        snapshot_limit = st.slider(
            "Number of snapshots to load",
            min_value=5,
            max_value=80,
            value=30,
            key=f"{state_prefix}_limit",
        )
        load_wayback = st.form_submit_button("Load Snapshots")

    if load_wayback:
        snapshot_response = api_get(
            f"/monitor/wayback/snapshots?url={quote_plus(url)}&limit={snapshot_limit}"
        )
        if snapshot_response:
            st.session_state[state_snapshots_key] = snapshot_response.get("snapshots", [])

    snapshots_data = st.session_state.get(state_snapshots_key, [])
    if not snapshots_data:
        st.info("Load snapshots for this URL to compare historical changes.")
        return

    st.success(f"Loaded {len(snapshots_data)} snapshots.")

    timestamp_dates: list[datetime] = []
    for snap in snapshots_data:
        dt = _parse_wayback_ts(snap.get("timestamp", ""))
        if dt is not None:
            timestamp_dates.append(dt)

    if len(timestamp_dates) < 2:
        st.warning("Need at least two valid snapshots to compare.")
        return

    min_date = min(timestamp_dates).date()
    max_date = max(timestamp_dates).date()

    col_older, col_newer = st.columns(2)
    with col_older:
        older_date = st.date_input(
            "Older snapshot date",
            value=min_date,
            min_value=min_date,
            max_value=max_date,
            key=f"{state_prefix}_older_date",
        )
    with col_newer:
        newer_date = st.date_input(
            "Newer snapshot date",
            value=max_date,
            min_value=min_date,
            max_value=max_date,
            key=f"{state_prefix}_newer_date",
        )

    older_snap = _pick_snapshot_for_date(snapshots_data, older_date, prefer_latest=False)
    newer_snap = _pick_snapshot_for_date(snapshots_data, newer_date, prefer_latest=True)

    if older_snap is None:
        st.warning("No snapshot found on selected older date. Choose another date.")
    if newer_snap is None:
        st.warning("No snapshot found on selected newer date. Choose another date.")

    if older_snap and newer_snap:
        older_ts = older_snap["timestamp"]
        newer_ts = newer_snap["timestamp"]
        st.caption(
            "Comparing snapshots: "
            f"{older_snap.get('captured_at', older_ts)} -> {newer_snap.get('captured_at', newer_ts)}"
        )

        if older_ts >= newer_ts:
            st.error("Older snapshot must be earlier than newer snapshot.")
        elif st.button("Compare Snapshot Changes", type="primary", key=f"{state_prefix}_compare_btn"):
            compare_response = api_post(
                "/monitor/wayback/compare",
                {
                    "url": url,
                    "older_timestamp": older_ts,
                    "newer_timestamp": newer_ts,
                },
            )
            if compare_response:
                st.markdown(f"**Summary:** {compare_response.get('summary', '')}")
                if compare_response.get("added_snippets"):
                    st.markdown("**Added snippets:**")
                    st.code(
                        format_snippet_ids(compare_response["added_snippets"])[:2000],
                        language="text",
                    )
                if compare_response.get("diff_text"):
                    st.markdown("**Diff:**")
                    st.code(compare_response["diff_text"][:7000], language="diff")
                else:
                    st.info("No textual differences were found for that snapshot pair.")

# ---------------------------------------------------------------------------
# Tab 0 - Home
# ---------------------------------------------------------------------------

with tab_home:
    st.subheader("How it works")
    st.write("1. Create a project to group related links.")
    st.write("2. Add 3 to 8 links such as pricing, docs, and policy pages.")
    st.write("3. Open the Monitor tab and compare two archived snapshots.")
    st.write("4. Review diffs, summaries, and snippet evidence.")
    st.write("5. Use History to inspect recent checks per link.")

# ---------------------------------------------------------------------------
# Tab 1 – Projects & Links
# ---------------------------------------------------------------------------

with tab_projects:
    st.subheader("Create Project")
    with st.form("create_project"):
        proj_name = st.text_input("Project name")
        proj_desc = st.text_input("Description (optional)")
        submitted = st.form_submit_button("Create")
        if submitted:
            cleaned_name = proj_name.strip()
            if not cleaned_name:
                st.warning("Project name is required.")
            else:
                result = api_post(
                    "/projects/", {"name": cleaned_name, "description": proj_desc or None}
                )
                if result:
                    st.success(f"Project **{result['name']}** created!")
                    st.rerun()

    st.divider()
    st.subheader("Your Projects")
    projects = api_get("/projects/") or []

    for proj in projects:
        with st.expander(f"📁 {proj['name']}  ({proj['link_count']} links)", expanded=False):
            st.caption(f"ID: `{proj['id']}`")
            if proj.get("description"):
                st.write(proj["description"])

            # List links
            links = api_get(f"/projects/{proj['id']}/links") or []
            if links:
                for link in links:
                    col1, col2 = st.columns([4, 1])
                    col1.markdown(f"🔗 [{link.get('label') or link['url']}]({link['url']})")
                    if col2.button("🗑️", key=f"del_link_{link['id']}"):
                        if api_delete(f"/projects/{proj['id']}/links/{link['id']}"):
                            st.success("Link removed.")
                            st.rerun()
            else:
                st.info("No links yet. Add one below.")

            # Add link form
            st.markdown("**Add Link**")
            with st.form(f"add_link_{proj['id']}"):
                url_input = st.text_input("URL", key=f"url_{proj['id']}")
                label_input = st.text_input("Label (optional)", key=f"label_{proj['id']}")
                add_btn = st.form_submit_button("Add Link")
                if add_btn:
                    clean_url = url_input.strip()
                    if not clean_url:
                        st.warning("Please enter a link URL.")
                    elif not is_valid_http_url(clean_url):
                        st.warning("Please enter a valid http(s) URL, for example https://example.com/pricing.")
                    else:
                        result = api_post(
                            f"/projects/{proj['id']}/links",
                            {"url": clean_url, "label": label_input or None},
                        )
                        if result:
                            st.success(f"Link added: {result['url']}")
                            st.rerun()

            # Delete project
            if st.button("Delete project", key=f"del_proj_{proj['id']}"):
                if api_delete(f"/projects/{proj['id']}"):
                    st.success("Project deleted.")
                    st.rerun()


# ---------------------------------------------------------------------------
# Tab 2 – Monitor (Check Now)
# ---------------------------------------------------------------------------

with tab_monitor:
    st.subheader("Monitoring Check")
    st.write("Select a project link and compare historical snapshots.")

    projects_list = api_get("/projects/") or []
    if not projects_list:
        st.info("Create a project first.")
    else:
        project_options = {p["name"]: p for p in projects_list}
        selected_name = st.selectbox("Select project", list(project_options.keys()))
        selected_project = project_options[selected_name]
        selected_id = selected_project["id"]

        st.divider()
        st.subheader("Snapshot Compare For Project Links")
        links_for_project = api_get(f"/projects/{selected_id}/links") or []
        if not links_for_project:
            st.info("Add links to this project to use Wayback comparison here.")
        else:
            link_options = {
                (link.get("label") or link["url"]): link for link in links_for_project
            }
            selected_link_label = st.selectbox(
                "Select link for snapshot compare",
                list(link_options.keys()),
                key="monitor_snapshot_link",
            )
            selected_link = link_options[selected_link_label]
            st.caption(f"URL: {selected_link['url']}")
            render_wayback_compare_for_url(
                selected_link["url"],
                state_prefix=f"monitor_snapshot_{selected_link['id']}",
            )


# ---------------------------------------------------------------------------
# Tab 3 – History
# ---------------------------------------------------------------------------

with tab_history:
    st.subheader("Check Run History")

    projects_hist = api_get("/projects/") or []
    if not projects_hist:
        st.info("Create a project first.")
    else:
        project_opts_hist = {p["name"]: p["id"] for p in projects_hist}
        selected_hist_name = st.selectbox(
            "Select project", list(project_opts_hist.keys()), key="hist_proj"
        )
        selected_hist_id = project_opts_hist[selected_hist_name]

        if st.button("Load History"):
            history = api_get(f"/monitor/{selected_hist_id}/history") or []
            if not history:
                st.info("No check runs yet.")
            else:
                for run in history:
                    with st.expander(
                        f"🕐 {run['checked_at']}  |  Link: {run['link_id'][:8]}…",
                        expanded=False,
                    ):
                        if run.get("error"):
                            st.error(run["error"])
                        st.markdown(f"**Status code:** {run.get('status_code', 'N/A')}")
                        if run.get("summary"):
                            st.markdown(f"**Summary:** {run['summary']}")
                        if run.get("added_snippets"):
                            st.markdown("**Added snippets:**")
                            st.code(format_snippet_ids(run["added_snippets"])[:2000], language="text")
                        if run.get("diff_text"):
                            st.code(run["diff_text"][:5000], language="diff")


# ---------------------------------------------------------------------------
# Tab 4 - Status
# ---------------------------------------------------------------------------

with tab_status:
    st.subheader("System Status")
    st.write("Check backend, database, and LLM connectivity from one page.")
    if st.button("Refresh Status"):
        render_health_panel()
    else:
        st.info("Click 'Refresh Status' to load current health details.")


