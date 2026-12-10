"""Animated analysis page. All model and comparable data comes through HTTP."""
from html import escape
import altair as alt
import pandas as pd
import requests
import streamlit as st
from explorer.design import section_heading


FEATURE_LABELS = {"living_area_sqft": "Living area", "bedrooms": "Bedrooms", "full_baths": "Full baths",
    "half_baths": "Half baths", "year_built": "Year built", "latitude": "Latitude", "longitude": "Longitude",
    "zip_code": "ZIP code", "property_type": "Property type"}


def request_data(base_url, route, params=None):
    try:
        response = requests.get(base_url.rstrip("/") + route, params=params, timeout=30)
        response.raise_for_status()
        return response.json()
    except requests.HTTPError as error:
        try:
            detail = error.response.json().get("detail", "Request failed")
        except ValueError:
            detail = "Unexpected server response."
        st.error(f"API error: {detail}")
    except (requests.RequestException, ValueError):
        st.error("Cannot load API data. Check the backend address and start FastAPI.")
    return None


def styled_chart(chart):
    return chart.configure(background="transparent", font="-apple-system, BlinkMacSystemFont, sans-serif").configure_view(
        stroke=None).configure_axis(labelColor="#86868b", titleColor="#86868b", labelFontSize=11,
        titleFontSize=11, titleFontWeight="normal", titlePadding=16, gridColor="#eef0f5",
        tickSize=0, domain=False, labelPadding=10)


def render_model_report(report):
    section_heading("01", "MEASURED, NOT ASSUMED", "How well does the model see?",
        "Three measures of performance on homes the model did not train on. A useful starting point for understanding its limits.")
    with st.container(key="insights_metrics"):
        st.markdown(f'<div class="model-badge"><span>{escape(report["model_name"])}</span>{report["test_rows"]:,} held-out homes</div>', unsafe_allow_html=True)
        c1, c2, c3 = st.columns(3)
        c1.metric("Average absolute error · MAE", f"${report['metrics']['mae']:,.0f}")
        c2.metric("Root mean squared error · RMSE", f"${report['metrics']['rmse']:,.0f}")
        c3.metric("Explained variation · R²", f"{report['metrics']['r2']:.3f}")
        st.caption("MAE and RMSE are in historical USD; lower is better. R² is relative to a mean-price baseline and can be negative.")
    section_heading("02", "BEHIND THE ESTIMATE", "Every input tells a story.",
        "Shuffle one input at a time. The larger the loss in performance, the more this particular model relies on that signal.")
    with st.container(key="insights_importance"):
        st.markdown('<div class="chart-eyebrow">MODEL SIGNALS</div><div class="chart-title">What shapes a prediction?</div>', unsafe_allow_html=True)
        importance = pd.DataFrame(report["feature_importances"])
        importance["label"] = importance.feature.map(lambda value: FEATURE_LABELS.get(value, value))
        importance["lower"] = importance.importance - importance["std"]
        importance["upper"] = importance.importance + importance["std"]
        bars = alt.Chart(importance).mark_bar(cornerRadiusEnd=5, height=22).encode(
            x=alt.X("importance:Q", title="Decrease in held-out R² when shuffled"),
            y=alt.Y("label:N", sort=alt.SortField(field="importance", order="descending"), title=None),
            color=alt.condition(alt.datum.importance >= 0, alt.value("#4489dc"), alt.value("#b4a2ce")),
            tooltip=[alt.Tooltip("feature:N", title="Input"), alt.Tooltip("importance:Q", title="R² decrease", format=".4f"), alt.Tooltip("std:Q", title="Std. across repeats", format=".4f")])
        errors = alt.Chart(importance).mark_rule(color="#345b87", strokeWidth=1).encode(
            x="lower:Q", x2="upper:Q", y=alt.Y("label:N", sort=alt.SortField(field="importance", order="descending")))
        st.altair_chart(styled_chart((bars + errors).properties(height=max(240, 40 * len(importance)))), use_container_width=True)
        strongest = importance.sort_values("importance", ascending=False).iloc[0]
        if strongest["importance"] > 0:
            st.markdown(f'<div class="insight-takeaway"><strong>{escape(str(strongest["label"]))}</strong> is the strongest measured signal in this model’s held-out evaluation. Importance describes model reliance, not a guaranteed price effect.</div>', unsafe_allow_html=True)
        st.caption(report["importance_method"] + ". Thin lines show ±1 standard deviation across repeats, not confidence intervals. Correlated inputs may share importance.")
    section_heading("03", "PREDICTION MEETS REALITY", "A closer look at the fit.",
        "Each point is a held-out home. Near the diagonal, the estimate and actual sale price agree. Further away, the model has more to explain.")
    with st.container(key="insights_accuracy"):
        st.markdown('<div class="chart-eyebrow">THE REALITY CHECK</div><div class="chart-title">Predicted vs. actual.</div>', unsafe_allow_html=True)
        points = pd.DataFrame(report["evaluation_points"])
        lower = min(points.actual.min(), points.predicted.min())
        upper = max(points.actual.max(), points.predicted.max())
        scatter = alt.Chart(points).mark_circle(size=47, opacity=0.48, color="#4285d4", stroke="white", strokeWidth=.4).encode(
            x=alt.X("actual:Q", title="Actual sale price · USD", scale=alt.Scale(zero=False), axis=alt.Axis(format="~s")),
            y=alt.Y("predicted:Q", title="Predicted sale price · USD", scale=alt.Scale(zero=False), axis=alt.Axis(format="~s")),
            tooltip=[alt.Tooltip("actual:Q", title="Actual", format="$,.0f"), alt.Tooltip("predicted:Q", title="Predicted", format="$,.0f")])
        diagonal = alt.Chart(pd.DataFrame({"actual": [lower, upper], "predicted": [lower, upper]})).mark_line(color="#b2bac9", strokeDash=[5, 5], strokeWidth=1.5).encode(x="actual:Q", y="predicted:Q")
        st.altair_chart(styled_chart((scatter + diagonal).properties(height=420).interactive()), use_container_width=True)
        st.caption(f"{len(points):,} held-out homes shown · Hover for exact prices. Drag to pan; scroll over the chart to zoom. Dashed line: predicted = actual.")
    with st.expander("Model details, data & interpretation"):
        st.write(report["dataset"])
        st.caption(f"Model ID: {report['model_id']} · {report['split_description']}")
        for note in report["notes"]:
            st.write("• " + note)


@st.cache_data(ttl=300, show_spinner=False)
def property_catalog(base_url, property_type):
    """Cache only the immutable property catalog, never user history or predictions."""
    response = requests.get(base_url.rstrip('/')+'/boston/properties',
                            params={'property_type': property_type}, timeout=30)
    response.raise_for_status()
    return response.json()
