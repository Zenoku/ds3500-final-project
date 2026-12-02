import altair as alt
import pandas as pd
import requests
import streamlit as st

from app.api_client import (
    delete_history_record,
    get_history,
    get_history_record,
    predict_saved_listing,
)

st.title("Prediction history")

with st.sidebar:
    st.header("Filter history")
    neighborhood = st.text_input("Neighborhood").strip()
    start_date = st.date_input("From (UTC)", value=None)
    end_date = st.date_input("Through (UTC)", value=None)

with st.form("saved_listing"):
    record_id = st.number_input("Saved listing ID", min_value=1, step=1)
    look_up = st.form_submit_button("Look up")
    predict_again = st.form_submit_button("Predict again")
    delete = st.form_submit_button("Delete record")

try:
    if look_up:
        record = get_history_record(record_id)
        st.metric("Saved price", f"${record['predicted_price']:,.2f}")
        st.dataframe(pd.DataFrame([record["features"]]), hide_index=True)
    if predict_again:
        price = predict_saved_listing(record_id)
        st.metric("New predicted price", f"${price:,.2f}")
        st.success("Saved as a new history record.")
    if delete:
        delete_history_record(record_id)
        st.success(f"Deleted record #{record_id}.")
except requests.HTTPError as error:
    if error.response.status_code == 404:
        st.warning(f"Record #{record_id} was not found.")
    else:
        st.error(f"Saved listing request failed (HTTP {error.response.status_code}).")
except requests.RequestException:
    st.error("Could not connect to the prediction API.")

if start_date and end_date and start_date > end_date:
    st.warning("Choose a start date on or before the end date.")
    st.stop()

params = {}
if neighborhood:
    params["neighborhood"] = neighborhood
if start_date:
    params["start_date"] = start_date.isoformat()
if end_date:
    params["end_date"] = end_date.isoformat()

try:
    records = get_history(params)
except requests.RequestException:
    st.error("Could not load history. Check that the prediction API is running.")
    st.stop()

if not records:
    st.info("No predictions match these filters. Submit a prediction to add a record.")
    st.stop()

table = pd.DataFrame(
    {
        "id": record["id"],
        "created_at": record["created_at"],
        "predicted_price": record["predicted_price"],
        **record["features"],
    }
    for record in records
)
table["created_at"] = pd.to_datetime(table["created_at"], format="ISO8601", utc=True)
st.dataframe(
    table,
    hide_index=True,
    column_config={
        "id": "Listing ID",
        "created_at": "Saved at (UTC)",
        "predicted_price": st.column_config.NumberColumn("Predicted price", format="dollar"),
    },
)
st.subheader("Predicted prices over time")
chart = (
    alt.Chart(table)
    .mark_line(point=True)
    .encode(
        x=alt.X("created_at:T", title="Saved at (UTC)", scale=alt.Scale(type="utc")),
        y=alt.Y("predicted_price:Q", title="Predicted price (USD)", scale=alt.Scale(zero=False)),
        tooltip=["id:Q", alt.Tooltip("predicted_price:Q", format="$,.2f")],
    )
)
st.altair_chart(chart)
