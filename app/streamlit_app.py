import streamlit as st
from explorer.design import apply_design, home_hero, page_header, site_footer

st.set_page_config(page_title='Boston Housing', page_icon='🏠', layout='wide')
apply_design()


def overview():
    home_hero()
    a, b, _ = st.columns([.95, 1.25, 1])
    with a, st.container(key="home_primary"):
        st.page_link('pages/1_Predict_Price.py', label='Explore an estimate →', width='stretch')
    with b:
        st.page_link('pages/5_Property_Map.py', label='Find a home on the map ↗', width='stretch')
    st.markdown('<div class="home-divider"></div>', unsafe_allow_html=True)
    page_header('ONE CITY. MORE WAYS TO SEE IT.', 'A home is more than a number.',
                'Start with a price. Look at the evidence. Then explore the streets around it.')
    items = [
        ('estimate', '01 / ESTIMATE', 'A price, with perspective.', 'Start with a Boston address. Explore how space, features and location inform an estimate.', 'pages/1_Predict_Price.py', 'Estimate a home →'),
        ('map', '02 / EXPLORE', 'Meet the neighborhood.', 'One selected home. Two similar sales. A map that puts them all in context.', 'pages/5_Property_Map.py', 'Explore the map →'),
        ('insights', '03 / UNDERSTAND', 'See behind the scenes.', 'Explore the model’s signals and see how its estimates compare with recorded sales.', 'pages/3_Model_Insights.py', 'View model insights →'),
        ('history', '04 / COMPARE', 'Your estimates, side by side.', 'Save your estimates, revisit them, and compare the details that make each home different.', 'pages/2_Prediction_History.py', 'Open your history →'),
    ]
    for row in [items[:2], items[2:]]:
        for column, (key, kicker, title, text, target, label) in zip(st.columns(2, gap='large'), row):
            with column, st.container(key='home_'+key):
                st.markdown(f'<div class="feature-kicker">{kicker}</div><h3 class="feature-title">{title}</h3><p class="feature-copy">{text}</p><div class="feature-art feature-art-{key}" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></div>', unsafe_allow_html=True)
                st.page_link(target, label=label, width='stretch')
    with st.container(key='home_data'):
        st.caption('THE DATA BEHIND THE EXPERIENCE')
        a, b, c = st.columns(3)
        a.metric('Recorded properties', '11,358')
        b.metric('Sale coverage', '2023–2025')
        c.metric('Property attributes', 'FY2026')
        st.caption('2025 coverage is partial. Historical transactions are not active listings. FY26 attributes can postdate sales.')


pages = [
    st.Page(overview, title='Overview', default=True),
    st.Page('pages/1_Predict_Price.py', title='Estimate', url_path='Predict_Price'),
    st.Page('pages/2_Prediction_History.py', title='History', url_path='Prediction_History'),
    st.Page('pages/3_Model_Insights.py', title='Insights', url_path='Model_Insights'),
    st.Page('pages/4_Comparable_Homes.py', title='Comparables', url_path='Comparable_Homes'),
    st.Page('pages/5_Property_Map.py', title='Explore map', url_path='Property_Map'),
]
st.navigation(pages, position='top').run()
site_footer()
