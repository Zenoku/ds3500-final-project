import streamlit as st
from explorer.design import apply_design
st.set_page_config(page_title='Boston Housing', page_icon='🏠', layout='wide')
apply_design()
st.caption('DS3500 / BOSTON HOUSING')
st.title('Find the story behind a home.')
st.write('Estimate a historical sale price, explore similar homes, and see the location in context.')
a,b,c = st.columns(3)
a.metric('Cleaned properties', '11,358')
b.metric('Recorded sales', '2023–2025')
c.metric('Property attributes', 'FY2026')
st.info('Open Predict Price, Prediction History, Model Insights, Comparable Homes or Property Map in the sidebar.')
st.caption('2025 coverage is partial. Historical transactions are not active listings. FY26 attributes can postdate sales.')
