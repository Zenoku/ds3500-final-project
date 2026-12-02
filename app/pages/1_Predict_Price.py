import requests
import streamlit as st

from app.api_client import get_predict_options, post_predict

st.title("Predict a home's sale price")

try:
    options = get_predict_options()
except requests.RequestException:
    st.error("Can't reach the API. Start it with: python -m uvicorn main:app --reload")
    st.stop()

with st.form("predict_form"):
    # Widgets must match HouseFeatures in src/models.py
    zip_code = st.selectbox("Zip code", options["zip_codes"])
    property_type = st.selectbox(
        "Property type", options["property_types"],
        format_func=lambda t: {"R1": "Single family", "CD": "Condo"}.get(t, t),
    )
    living_area_sqft = st.number_input("Living area (sq ft)", 200, 10000, 1200)
    year_built = st.number_input("Year built", 1800, 2026, 1950)
    bedrooms = st.slider("Bedrooms", 0, 10, 2)
    full_baths = st.slider("Full baths", 0, 8, 1)
    half_baths = st.slider("Half baths", 0, 5, 0)
    submitted = st.form_submit_button("Predict price")

if submitted:
    payload = {
        "living_area_sqft": living_area_sqft,
        "bedrooms": bedrooms,
        "full_baths": full_baths,
        "half_baths": half_baths,
        "year_built": year_built,
        "zip_code": zip_code,
        "property_type": property_type,
    }
    try:
        price = post_predict(payload)
        st.metric("Predicted sale price", f"${price:,.0f}")
        mae = options["test_metrics"]["mae"]
        st.caption(f"Typical error on held-out sales: about ±${mae:,.0f} (MAE). "
                   "Based on Boston sales from 2023-2025.")
    except ValueError as e:
        st.error(str(e))
    except requests.RequestException:
        st.error("The prediction request failed. Is the API running?")
