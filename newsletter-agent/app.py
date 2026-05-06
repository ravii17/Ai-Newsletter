from __future__ import annotations

import streamlit as st

from newsletter_agent.runner import run_newsletter_agent


st.set_page_config(page_title="Newsletter Agent", layout="wide")
st.title("Newsletter Agent (Mini Autonomous AI Agent)")

goal = st.text_area(
    "Goal",
    value="Create a weekly newsletter on latest AI agent news and send it to our subscribers.",
    height=90,
)
mode = st.radio("Mode", options=["autonomous", "hitl"], horizontal=True)

if "hitl_candidates" not in st.session_state:
    st.session_state.hitl_candidates = None
if "hitl_selection" not in st.session_state:
    st.session_state.hitl_selection = []

col1, col2 = st.columns([1, 1])

with col1:
    if st.button("Run agent", type="primary"):
        st.session_state.hitl_candidates = None
        st.session_state.hitl_selection = []
        with st.spinner("Running..."):
            result = run_newsletter_agent(goal, mode=mode)
        if result.get("status") == "needs_human_selection":
            st.session_state.hitl_candidates = result["candidates"]
            st.info("Human-in-the-loop: pick 5–7 items, then click Continue.")
        else:
            st.success("Done (simulated send). Files saved to outputs/.")
            with st.expander("Plan"):
                st.code(result.get("plan") or "")
            with st.expander("Tool use (log)"):
                st.write(result.get("tool_log") or [])
            st.subheader("Subject")
            st.code(result["subject"])
            st.subheader("Newsletter (Markdown)")
            st.markdown(result["markdown"])
            with st.expander("HTML"):
                st.code(result["html"])
            st.subheader("Saved files")
            st.json(result["saved"])

with col2:
    st.subheader("Agent output details")
    st.caption("In HITL mode, you’ll see candidate items here after the first run.")

    candidates = st.session_state.hitl_candidates
    if candidates:
        options = [f"{c['title']} — {c['source']}" for c in candidates]
        url_by_label = {f"{c['title']} — {c['source']}": c["url"] for c in candidates}
        selection = st.multiselect("Select 5–7 items", options=options, default=options[:6])
        st.session_state.hitl_selection = [url_by_label[s] for s in selection]

        if st.button("Continue (generate newsletter)"):
            with st.spinner("Generating newsletter from your selection..."):
                result = run_newsletter_agent(goal, mode="hitl", selected_urls=st.session_state.hitl_selection)
            st.success("Done (simulated send). Files saved to outputs/.")
            with st.expander("Plan"):
                st.code(result.get("plan") or "")
            with st.expander("Tool use (log)"):
                st.write(result.get("tool_log") or [])
            st.subheader("Subject")
            st.code(result["subject"])
            st.subheader("Newsletter (Markdown)")
            st.markdown(result["markdown"])
            with st.expander("HTML"):
                st.code(result["html"])
            st.subheader("Saved files")
            st.json(result["saved"])

