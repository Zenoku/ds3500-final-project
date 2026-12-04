import requests
import pandas as pd
import streamlit as st
from app.api_client import API_URL, get_predict_options
st.set_page_config(page_title="Boston · Comparable Homes", layout="wide")
st.title('Compare recorded Boston sales')
try:
    options=get_predict_options()
    zip_code=st.selectbox('ZIP code',options['categories']['zip_code'])
    kind=st.selectbox('Property type',['CD','R1'])
    area=st.number_input('Living area (sq ft)',200.0,15000.0,1200.0)
    beds=st.number_input('Bedrooms',0,10,2)
    tolerance=st.slider('Area tolerance',0.0,1.0,.25)
    r=requests.get(API_URL+'/comparables',params=dict(zip_code=zip_code,property_type=kind,living_area_sqft=area,bedrooms=beds,size_tolerance=tolerance),timeout=15)
    r.raise_for_status()
    data=r.json()
    st.caption(data['price_basis'])
    if data['homes']:
        st.dataframe(pd.DataFrame(data['homes']),hide_index=True)
    else:
        st.info('No matches. Widen the area tolerance or choose another ZIP code.')
except requests.RequestException:
    st.error('Could not load comparable homes. Check the API.')
