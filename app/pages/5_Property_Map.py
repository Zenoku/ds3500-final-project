import streamlit as st
from app.api_client import API_URL
from explorer.boston_page import render_boston_map
st.set_page_config(page_title="Boston · Property Map", layout="wide")
render_boston_map(API_URL, allow_predict=True)
