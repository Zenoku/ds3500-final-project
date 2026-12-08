"""Boston comparison preview with a linked real-imagery panel."""
import os
import requests
import streamlit as st
from person3.design import apply_design, page_header
from person3.ui import request_data, property_catalog
from person3.map_ui import build_deck
from person3.street_view import render_street_view

def selection_changed():
    event = st.session_state.get('boston_map', {})
    for rows in event.get('selection', {}).get('objects', {}).values():
        if rows:
            st.session_state['boston_pending'] = rows[0]['source_id']
            return


def as_map_home(home):
    return dict(home, source_id=home['property_id'], living_area=home['living_area_sqft'],
                neighborhood='ZIP '+home['zip_code'])


def render_boston_map(base, allow_predict=False):
    apply_design()
    page_header('HOMES IN CONTEXT', 'A local perspective.', 'One home. Two similar sales. A closer look at the streets that connect them.')
    st.caption('2023–2025 recorded sales · Boston FY26 property attributes · Historical sales, not active listings or model predictions')
    kind_col, zip_col = st.columns(2)
    kind = kind_col.selectbox('Property type', ['CD', 'R1'], format_func=lambda v: {'CD': 'Condominium', 'R1': 'Single-family home'}[v])
    try:
        data = property_catalog(base, kind)
    except requests.RequestException:
        st.error('We could not load the property catalog. Please try again.')
        st.stop()
    if data is None or not data['homes']:
        st.info('No Boston homes available for this property type.')
        st.stop()
    homes = data['homes']
    by_id = {h['property_id']: h for h in homes}
    pending = st.session_state.pop('boston_pending', None)
    if pending in by_id:
        st.session_state['boston_house'] = pending
        st.session_state['boston_zip'] = 'All ZIP codes'
    zip_code = zip_col.selectbox('ZIP area', ['All ZIP codes']+sorted({h['zip_code'] for h in homes}), key='boston_zip')
    choices = [h['property_id'] for h in homes if zip_code == 'All ZIP codes' or h['zip_code'] == zip_code]
    if st.session_state.get('boston_house') not in choices:
        st.session_state['boston_house'] = choices[0]
    pid = st.selectbox('Select a home, or click a map pin', choices, key='boston_house',
                       format_func=lambda v: f"{by_id[v]['address']} · {by_id[v]['living_area_sqft']:,.0f} sq ft · ${by_id[v]['sale_price']:,.0f}")
    result = request_data(base, f'/boston/properties/{pid}/recommendations')
    if result is None:
        st.stop()
    map_result = {'selected': as_map_home(result['selected']), 'recommendations': [as_map_home(h) for h in result['recommendations']]}
    left, right = st.columns([2.1, 1], gap='large')
    with left:
        st.caption('🔵 Selected home　🟠 Similar home 1　🟣 Similar home 2')
        st.pydeck_chart(build_deck([as_map_home(by_id[v]) for v in choices], map_result), height=520,
                        key='boston_map', selection_mode='single-object', on_select=selection_changed)
        st.caption('Drag and zoom to explore streets. Nearby pins are slightly offset for visibility; geographic coordinates are unchanged. Condo units may share a building location.')
    with right, st.container(key='map_imagery'):
        render_street_view(result['selected'])
    cards = [result['selected']]+result['recommendations']
    for index, (column, home) in enumerate(zip(st.columns(len(cards)), cards)):
        with column, st.container(border=True, key=f'property_card_{index}'):
            st.caption(['SELECTED HOME', 'SIMILAR HOME 01', 'SIMILAR HOME 02'][index])
            st.markdown(f"### ${home['sale_price']:,.0f}")
            st.write(home['address'])
            st.caption(f"{home['living_area_sqft']:,.0f} sq ft · {home['bedrooms']} beds · {home['full_baths']} full baths · Sold {home['sale_date']}")
            if index:
                st.caption(home['match_reason'])
    if result['expanded_search']:
        st.info('Fewer than two candidates in this ZIP area; recommendations also consider other ZIP codes.')
    with st.expander('Data and comparison method'):
        st.write(result['method'])
        st.caption('Conservative cleaned sample: pending review records are excluded. FY26 attributes can postdate the sale. This preview does not certify market-value estimates or arms-length transfers.')
        st.markdown('[Boston property and sales data](https://content.boston.gov/departments/assessing/property-data-and-information) · [Esri imagery source and terms](https://goto.arcgisonline.com/maps/World_Imagery)')

    if allow_predict and st.button('Estimate selected home and save to history', type='primary'):
        try:
            response = requests.post(base+f'/boston/properties/{pid}/predict', timeout=20)
            response.raise_for_status()
            prediction = response.json()
            st.metric('Estimated historical sale price', f"${prediction['prediction']:,.0f}")
            st.success('Saved to prediction history · '+prediction['model_id'])
        except requests.RequestException as error:
            st.error(f'Prediction unavailable: {error}')

if __name__ == '__main__':
    st.set_page_config(page_title='Boston · Homes in context', page_icon='📍', layout='wide')
    render_boston_map(os.environ.get('BOSTON_API_URL', 'http://127.0.0.1:8015'))
