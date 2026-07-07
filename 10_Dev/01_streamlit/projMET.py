import streamlit as st
from utils import utils


if "df" not in st.session_state:
    st.session_state.df = utils.load_met_excel("TESTMetObjects.xlsx")
    
st.switch_page("pages/accueil.py")
    