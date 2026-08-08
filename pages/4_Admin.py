import streamlit as st

st.set_page_config(page_title="Admin", layout="wide")
st.title("Admin")
st.caption("Bonus page -- user engagement/activity monitoring. Not part of the graded scope.")

st.info(
    "TODO (build last, after the 3 graded pages + README are solid): log page views and "
    "filter usage to a local SQLite file via st.session_state, then chart activity here."
)
