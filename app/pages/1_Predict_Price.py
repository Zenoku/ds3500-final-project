import requests
import streamlit as st
from app.api_client import API_URL, get_predict_options, post_predict
from explorer.design import apply_design

apply_design()
st.set_page_config(page_title="Boston · Predict Price", layout="wide")
st.title('A Boston home, in perspective.')
st.caption('Estimate historical sale prices using Boston 2023–2025 sales and FY26 property attributes.')
try:
    options = get_predict_options()
    kind = st.selectbox('Property type', ['CD', 'R1'], format_func=lambda x: {'CD':'Condominium', 'R1':'Single-family home'}[x])
    response = requests.get(API_URL+'/boston/properties', params={'property_type':kind}, timeout=15)
    response.raise_for_status()
    homes = response.json()['homes']
    zip_code = st.selectbox('ZIP code', sorted({h['zip_code'] for h in homes}))
    choices = {h['property_id']:h for h in homes if h['zip_code']==zip_code}
    pid = st.selectbox('Choose an address for location and initial attributes', list(choices), format_func=lambda x: choices[x]['address'])
    home = choices[pid]
except requests.RequestException:
    st.error('Start the API: python -m uvicorn main:app --reload')
    st.stop()

st.caption('Location comes from the recorded parcel centroid. Edit physical attributes to explore a scenario.')
with st.form('predict_'+pid):
    area = st.number_input('Living area (sq ft)', 200.0, 15000.0, float(home['living_area_sqft']))
    beds = st.number_input('Bedrooms', 0, 10, int(home['bedrooms']))
    full = st.number_input('Full baths', 1, 10, int(home['full_baths']))
    half = st.number_input('Half baths', 0, 10, int(home['half_baths']))
    year = st.number_input('Year built', 1600, 2026, int(home['year_built']))
    submitted = st.form_submit_button('Estimate and save')
if submitted:
    try:
        payload = dict(living_area_sqft=area, bedrooms=beds, full_baths=full, half_baths=half,
                       year_built=year, latitude=home['latitude'], longitude=home['longitude'],
                       zip_code=zip_code, property_type=kind)
        price = post_predict(payload)
        st.metric('Estimated historical sale price', f'${price:,.0f}')
        st.success('Saved to prediction history.')
    except (requests.RequestException, ValueError) as error:
        st.error(str(error))
st.caption(f"Held-out 2025 MAE: ${options['test_metrics']['mae']:,.0f}. This is aggregate error, not an individual confidence interval.")
with st.expander('Data and model limitations'):
    for note in options['limits']:
        st.write(note)
