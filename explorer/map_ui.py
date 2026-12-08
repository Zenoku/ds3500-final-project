"""Interactive street map: select an Ames property and inspect two recommendations."""
import base64
import math
import pandas as pd
import pydeck as pdk
import streamlit as st


def pin_icon(color):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="64" viewBox="0 0 48 64"><path d="M24 62C20 53 3 36 3 24a21 21 0 1 1 42 0C45 36 28 53 24 62Z" fill="{color}" stroke="white" stroke-width="2"/><circle cx="24" cy="24" r="7" fill="white"/></svg>'
    return {"url": "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode(),
            "width": 48, "height": 64, "anchorY": 64, "mask": False}


def build_deck(homes, result):
    primary = result["selected"]
    featured = [dict(primary, role="Selected home", icon=pin_icon("#1671e3"))]
    for index, home in enumerate(result["recommendations"], 1):
        featured.append(dict(home, role=f"Similar home {index}", icon=pin_icon(["#e28c43", "#8a71c4"][index-1])))
    for index, home in enumerate(featured):
        home["price_label"] = f"${home['sale_price']:,.0f}"
        close = any(other is not home and
                    math.hypot((home['latitude']-other['latitude'])*111000,
                               (home['longitude']-other['longitude'])*82000) < 35
                    for other in featured)
        # Spread close pins in screen pixels; never alter geographic coordinates.
        home['pin_offset'] = [[0, -10], [-17, 7], [17, 7]][index] if close else [0, 0]
    background = [dict(h, role="Historical home", price_label=f"${h['sale_price']:,.0f}") for h in homes]
    layers = [
        pdk.Layer("ScatterplotLayer", background, id="browse-homes", get_position=["longitude", "latitude"],
                  get_radius=12, radius_min_pixels=3, radius_max_pixels=5,
                  get_fill_color=[111, 143, 177, 110], pickable=True),
        pdk.Layer("IconLayer", featured, id="property-pins", get_position=["longitude", "latitude"],
                  get_icon="icon", get_size=44, get_pixel_offset="pin_offset", pickable=True),
    ]
    span = max(max(h["longitude"] for h in featured)-min(h["longitude"] for h in featured),
               max(h["latitude"] for h in featured)-min(h["latitude"] for h in featured), .006)
    view = pdk.ViewState(latitude=sum(h["latitude"] for h in featured)/len(featured),
                         longitude=sum(h["longitude"] for h in featured)/len(featured),
                         zoom=max(10, min(16, math.log2(360/span)-1.7)), pitch=0)
    return pdk.Deck(layers=layers, initial_view_state=view, map_provider="carto",
                    map_style=pdk.map_styles.CARTO_ROAD,
                    tooltip={"text": "{role}\nPID: {source_id}\n{neighborhood} · {bedrooms} bedrooms\n{living_area} sq ft\nHistorical sale: {price_label}"})


def _handle_map_selection():
    event = st.session_state.get("explorer_street_map")
    if not event:
        return
    selection = event.get("selection", {})
    for rows in selection.get("objects", {}).values():
        if rows and rows[0].get("source_id"):
            st.session_state["explorer_map_pending"] = rows[0]["source_id"]
            return


def render_property_map(base_url, fetch):
    from explorer.design import section_heading
    section_heading("01", "ONE HOME. TWO POSSIBILITIES.", "Find your point of comparison.",
                    "Choose a historical home. See two similar properties on a street map, and understand why they match.")
    data = fetch(base_url, "/properties")
    if data is None:
        return
    if not data["homes"]:
        st.info("No homes have matched coordinates yet.")
        return
    homes = data["homes"]
    by_id = {h["source_id"]: h for h in homes}
    pending = st.session_state.pop("explorer_map_pending", None)
    if pending in by_id:
        st.session_state["explorer_map_house"] = pending
        st.session_state["explorer_map_neighborhood"] = "All neighborhoods"
    with st.container(key="insights_map_controls"):
        filter_column, home_column = st.columns([1, 2])
        district = filter_column.selectbox("Browse neighborhood", ["All neighborhoods"] + sorted({h["neighborhood"] for h in homes}), key="explorer_map_neighborhood")
        choices = [h["source_id"] for h in homes if district == "All neighborhoods" or h["neighborhood"] == district]
        if st.session_state.get("explorer_map_house") not in choices:
            st.session_state["explorer_map_house"] = choices[0]
        source_id = home_column.selectbox("Select a home — or click a point on the map", choices, key="explorer_map_house",
            format_func=lambda pid: f"PID {pid} · {by_id[pid]['neighborhood']} · {by_id[pid]['living_area']:,.0f} sq ft · {by_id[pid]['bedrooms']} beds · ${by_id[pid]['sale_price']:,.0f}")
    result = fetch(base_url, f"/properties/{source_id}/recommendations")
    if result is None:
        return
    st.caption("🔵 Selected home　🟠 Similar home 1　🟣 Similar home 2　· Small dots: other historical homes. Click any marker to make it the selected home.")
    map_column, imagery_column = st.columns([2.1, 1], gap="large")
    with map_column:
        st.pydeck_chart(build_deck(homes, result), height=440, key="explorer_street_map",
                        selection_mode="single-object", on_select=_handle_map_selection)
    with imagery_column:
        from explorer.street_view import render_street_view
        render_street_view(result["selected"])
    st.caption("Drag to move · Scroll or pinch to zoom · Hover for home details. Nearby pins are slightly offset for visibility; coordinates are unchanged. Street names load with the online CARTO/OpenStreetMap basemap and change with zoom; they are not historical 2006–2010 street records.")
    cards = [result["selected"]] + result["recommendations"]
    for index, (column, home) in enumerate(zip(st.columns(len(cards)), cards)):
        with column:
            with st.container(border=True):
                st.markdown(["**🔵 Selected home**", "**🟠 Similar home 1**", "**🟣 Similar home 2**"][index])
                st.markdown(f"### ${home['sale_price']:,.0f}")
                st.caption(f"PID {home['source_id']} · {home['neighborhood']} · Sold {home['sale_year']}")
                st.write(f"{home['living_area']:,.0f} sq ft · {home['bedrooms']} bedrooms · Quality {home['overall_quality']}/10")
                if index:
                    st.caption(home["match_reason"])
                    st.caption(f"Approx. straight-line distance: {home['distance_km']:.2f} km")
    if result["expanded_search"]:
        st.info("Fewer than two other mapped homes exist in this neighborhood; recommendations also consider other neighborhoods.")
    if len(result["recommendations"]) < 2:
        st.info("There are fewer than two other mapped homes available. Showing all available matches.")
    with st.expander("How recommendations and locations work"):
        st.write(result["method"])
        st.caption(f"Coordinate coverage: {data['mapped_homes']:,} / {data['total_homes']:,} homes. Unmatched homes are excluded from the map; no coordinates are invented.")
        st.caption(result["coordinate_note"])
        st.markdown("Sources: [Chosen Kaggle data](https://www.kaggle.com/datasets/shashanknecrothapa/ames-housing-dataset) · [AmesHousing geotags](https://github.com/topepo/AmesHousing) · [CARTO basemaps](https://carto.com/basemaps)")
        st.caption("All prices are historical actual sale prices, not available listings or new model predictions. Map tiles require an internet connection and load independently of the local API.")
