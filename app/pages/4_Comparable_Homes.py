import requests
import pandas as pd
import streamlit as st
from app.api_client import API_URL, get_predict_options
from explorer.design import apply_design, page_header

st.set_page_config(page_title='Boston · Comparable Homes', layout='wide')
apply_design()
page_header('REAL SALES. USEFUL CONTEXT.', 'See what compares.',
            'Look beyond one estimate. Find recorded sales with a similar size, location and bedroom count.')
try:
    options=get_predict_options()
    with st.container(key='comparable_controls'):
        a,b=st.columns(2)
        zip_code=a.selectbox('ZIP code',options['categories']['zip_code'])
        kind=b.selectbox('Property type',['CD','R1'],format_func=lambda v: {'CD':'Condominium','R1':'Single-family home'}[v])
        c,d=st.columns(2)
        area=c.number_input('Living area (sq ft)',200.0,15000.0,1200.0)
        beds=d.number_input('Bedrooms',0,10,2)
        tolerance_percent=st.slider('Area tolerance (%)',0,100,25,step=1,format='%d%%',
            help='Maximum percentage the living area can differ above or below the entered size.')
        tolerance=tolerance_percent/100
        st.caption(f'Matching area: {area*(1-tolerance):,.0f}–{area*(1+tolerance):,.0f} sq ft '
                   f'(±{tolerance_percent}% of {area:,.0f} sq ft).')
    r=requests.get(API_URL+'/comparables',params=dict(zip_code=zip_code,property_type=kind,living_area_sqft=area,bedrooms=beds,size_tolerance=tolerance),timeout=15)
    r.raise_for_status()
    data=r.json()
    with st.container(key='comparable_results'):
        st.caption('RECORDED SALES / YOUR MATCHES')
        st.subheader(f"{data['count']} comparable homes")
        st.caption(data['price_basis'])
        if data['homes']:
            frame=pd.DataFrame(data['homes'])
            columns=['address','sale_price','living_area_sqft','bedrooms','full_baths','sale_date','year_built']
            st.dataframe(frame[columns],hide_index=True,width='stretch',column_config={
                'address':'Address','sale_price':st.column_config.NumberColumn('Recorded sale',format='dollar'),
                'living_area_sqft':'Living area (sq ft)','bedrooms':'Beds','full_baths':'Full baths',
                'sale_date':'Sale date','year_built':'Year built'})
        else:
            st.info('No matches yet. Widen the area tolerance or try another ZIP code.')
except requests.RequestException:
    st.error('Could not load comparable homes. Check the API connection and try again.')
