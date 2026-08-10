import streamlit as st

st.set_page_config(page_title="SkillCorner Basketball Explorer", layout="wide")

pg = st.navigation([
    st.Page("pages/1_Shooting.py", title="Shooting", icon=":material/sports_basketball:"),
    st.Page("pages/2_Pick_and_Roll.py", title="Pick & Roll", icon=":material/swap_horiz:"),
    st.Page("pages/3_Player_Comparison.py", title="Player Comparison",
            icon=":material/compare_arrows:"),
    st.Page("pages/4_Admin.py", title="Admin", icon=":material/admin_panel_settings:"),
])
pg.run()
