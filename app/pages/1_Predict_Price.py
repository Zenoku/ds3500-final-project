from html import escape
import requests
import streamlit as st
from app.api_client import API_URL, get_predict_options, post_predict
from explorer.design import apply_design, page_header
from explorer.ui import property_catalog

st.set_page_config(page_title='Boston · Estimate', layout='wide')
apply_design()
page_header('THE PRICE PERSPECTIVE', 'A place to start.',
            'Choose a Boston home. Explore its features. See the estimate in context.')
try:
    options = get_predict_options()
    with st.container(key='estimate_location'):
        st.caption('01 / FIND YOUR HOME')
        type_col, zip_col = st.columns(2)
        kind = type_col.selectbox('Property type', ['CD', 'R1'], format_func=lambda x: {'CD':'Condominium', 'R1':'Single-family home'}[x])
        homes = property_catalog(API_URL, kind)['homes']
        zip_code = zip_col.selectbox('ZIP code', sorted({h['zip_code'] for h in homes}))
        choices = {h['property_id']:h for h in homes if h['zip_code']==zip_code}
        pid = st.selectbox('Choose an address for location and initial attributes', list(choices), format_func=lambda x: choices[x]['address'])
        home = choices[pid]
except requests.RequestException:
    st.error('We could not load the homes. Please check the API connection and try again.')
    st.stop()

left, right = st.columns([1.5, 1], gap='large')
with left, st.container(key='estimate_attributes'):
    st.caption('02 / EXPLORE THE DETAILS')
    with st.form('predict_'+pid):
        area = st.number_input('Living area (sq ft)', 200.0, 15000.0, float(home['living_area_sqft']))
        a, b = st.columns(2)
        beds = a.number_input('Bedrooms', 0, 10, int(home['bedrooms']))
        year = b.number_input('Year built', 1600, 2026, int(home['year_built']))
        c, d = st.columns(2)
        full = c.number_input('Full baths', 1, 10, int(home['full_baths']))
        half = d.number_input('Half baths', 0, 10, int(home['half_baths']))
        st.caption('Edit these attributes to explore a scenario. Location remains tied to the selected parcel.')
        submitted = st.form_submit_button('Estimate and save', type='primary', width='stretch')
with right, st.container(key='estimate_context'):
    st.markdown(f'<div class="context-kicker">YOUR SELECTED HOME</div><p class="context-address">{escape(home["address"])}</p><div class="context-detail">{home["living_area_sqft"]:,.0f} sq ft · {home["bedrooms"]} bedrooms<br>{home["full_baths"]} full baths · Built {home["year_built"]}<br>ZIP {escape(zip_code)}</div>', unsafe_allow_html=True)
    st.divider()
    st.caption('RECORDED SALE')
    st.markdown(f"### ${home['sale_price']:,.0f}")
    st.caption(f"Sold {home['sale_date']}. This recorded price is shown for context and is not a model input.")
if submitted:
    try:
        payload = dict(living_area_sqft=area, bedrooms=beds, full_baths=full, half_baths=half,
                       year_built=year, latitude=home['latitude'], longitude=home['longitude'],
                       zip_code=zip_code, property_type=kind)
        price = post_predict(payload)
        with st.container(border=True):
            st.metric('Estimated historical sale price', f'${price:,.0f}')
            st.success('Saved to prediction history.')
    except (requests.RequestException, ValueError) as error:
        st.error(str(error))
st.caption(f"Held-out 2025 MAE: ${options['test_metrics']['mae']:,.0f}. This is aggregate error, not an individual confidence interval.")
with st.expander('About this estimate'):
    for note in options['limits']:
        st.write(note)
