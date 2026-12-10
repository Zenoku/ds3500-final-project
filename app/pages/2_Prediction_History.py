import altair as alt
import pandas as pd
import requests
import streamlit as st

from explorer.design import apply_design, page_header

from app.api_client import (
    delete_history_record,
    get_history,
    get_history_record,
    predict_saved_listing,
)

st.set_page_config(page_title="Boston · Prediction History", layout="wide")
apply_design()
page_header('YOUR ESTIMATES, TOGETHER', 'A second look.', 'Revisit your estimates. Compare the details. Find a different perspective.')

with st.sidebar:
    st.header("Filter history")
    zip_code = st.text_input("ZIP code").strip()
    start_date = st.date_input("From (UTC)", value=None)
    end_date = st.date_input("Through (UTC)", value=None)

with st.container(key="history_actions"):
    with st.form("saved_listing"):
        record_id = st.number_input("Saved listing ID", min_value=1, step=1)
        a, b, c = st.columns(3)
        look_up = a.form_submit_button("Look up", width="stretch")
        predict_again = b.form_submit_button("Predict again", width="stretch")
        delete = c.form_submit_button("Delete record", width="stretch")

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
if zip_code:
    params["zip_code"] = zip_code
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
        "model_id": record["model_id"],
        "predicted_price": record["predicted_price"],
        **record["features"],
    }
    for record in records
)
table["created_at"] = pd.to_datetime(table["created_at"], format="ISO8601", utc=True)
with st.container(key="history_table"):
    st.caption(f"{len(table):,} SAVED ESTIMATES")
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_order=["id", "predicted_price", "living_area_sqft", "bedrooms", "zip_code", "property_type", "created_at", "model_id"],
        column_config={
            "id": "Listing ID",
            "created_at": "Saved at (UTC)",
            "predicted_price": st.column_config.NumberColumn("Predicted price", format="dollar"),
        },
    )
st.subheader("Compare saved predictions")
st.caption("Two estimates. One clear view of what changed.")
if len(records) < 2:
    st.caption("At least two predictions must match the current filters to compare them.")
else:
    records_by_id = {record["id"]: record for record in records}

    def comparison_label(listing_id: int) -> str:
        record = records_by_id[listing_id]
        return (
            f"#{listing_id} · ZIP {record['features']['zip_code']}"
            f" · ${record['predicted_price']:,.2f}"
        )

    selected = st.multiselect(
        "Saved estimates",
        options=list(records_by_id),
        format_func=comparison_label,
        max_selections=2,
        placeholder="Select two estimates",
        help="The first selection is the baseline. The price difference is the second minus the first.",
    )
    if len(selected) == 2:
        baseline, comparison = (records_by_id[listing_id] for listing_id in selected)
        baseline_price = baseline["predicted_price"]
        comparison_price = comparison["predicted_price"]
        difference = round(comparison_price - baseline_price, 2)

        baseline_col, comparison_col, difference_col = st.columns(3)
        baseline_col.metric(f"Baseline #{baseline['id']}", f"${baseline_price:,.2f}")
        comparison_col.metric(f"Comparison #{comparison['id']}", f"${comparison_price:,.2f}")
        sign = "+" if difference > 0 else "−" if difference < 0 else ""
        difference_col.metric("Price difference", f"{sign}${abs(difference):,.2f}")

        if baseline["model_id"] != comparison["model_id"]:
            st.caption("These estimates were saved using different model versions.")

        feature_labels = {
            "living_area_sqft": "Living area (sq ft)",
            "bedrooms": "Bedrooms",
            "full_baths": "Full bathrooms",
            "half_baths": "Half bathrooms",
            "year_built": "Year built",
            "zip_code": "ZIP code",
            "property_type": "Property type",
            "latitude": "Latitude",
            "longitude": "Longitude",
        }
        st.dataframe(
            [
                {
                    "Input": label,
                    f"Baseline #{baseline['id']}": str(baseline["features"][field]),
                    f"Comparison #{comparison['id']}": str(comparison["features"][field]),
                    "Changed": baseline["features"][field] != comparison["features"][field],
                }
                for field, label in feature_labels.items()
            ],
            hide_index=True,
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
