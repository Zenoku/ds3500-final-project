"""Street-map layers for the Boston property map: selected home plus two similar homes."""
import base64
import math
import pydeck as pdk


def pin_icon(color):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="64" viewBox="0 0 48 64"><path d="M24 62C20 53 3 36 3 24a21 21 0 1 1 42 0C45 36 28 53 24 62Z" fill="{color}" stroke="white" stroke-width="2"/><circle cx="24" cy="24" r="7" fill="white"/></svg>'
    return {"url": "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode(),
            "width": 48, "height": 64, "anchorY": 64, "mask": False}


def build_deck(homes, result):
    """`homes` are stored Boston properties; `result` is a recommendation response."""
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
    background = [dict(h, role="Recorded sale", price_label=f"${h['sale_price']:,.0f}") for h in homes]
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
                    tooltip={"text": "{role}\n{address}\n{zip_code} · {bedrooms} bedrooms\n{living_area_sqft} sq ft\nRecorded sale: {price_label}"})


def selected_property_id(event):
    """Property ID of the first map object the user clicked, or None."""
    for rows in (event or {}).get("selection", {}).get("objects", {}).values():
        if rows and rows[0].get("property_id"):
            return rows[0]["property_id"]
    return None
