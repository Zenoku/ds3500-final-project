"""Standalone map feature entry point, suitable for a separate demonstration."""
import os
import streamlit as st
from person3.design import apply_design
from person3.ui import request_data
from person3.map_ui import render_property_map

st.set_page_config(page_title="Ames — Property recommendation map", page_icon="📍", layout="wide")
apply_design()
render_property_map(os.environ.get("API_URL", "http://127.0.0.1:8013"), request_data)
