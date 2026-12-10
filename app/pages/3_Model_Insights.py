import requests
import streamlit as st
from app.api_client import API_URL
from explorer.design import apply_design, page_header
from explorer.ui import render_model_report
st.set_page_config(page_title='Boston · Model Insights', layout='wide')
apply_design()
page_header('BEHIND THE ESTIMATE', 'A clearer view of the model.', 'See what shapes a prediction, how it performs, and where its limits begin.')
try:
    response = requests.get(API_URL+'/model-info', timeout=15)
    response.raise_for_status()
    report = response.json()
except requests.RequestException:
    st.error('Model report unavailable. Start the API and train the Boston model.')
    st.stop()
render_model_report(report)
st.caption(f"Scatter displays {len(report['evaluation_points']):,} sampled homes; metrics use all {report['test_rows']:,} test homes.")
