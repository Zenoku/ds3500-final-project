"""Explainable two-home recommendations over the stored Boston properties."""
import math
from explorer.database import connect_readonly

COORDINATE_NOTE = "Locations are parcel centroids from the City of Boston GIS; condo units can share a building location."
METHOD = ("Require the same property type and prefer the same ZIP code when at least two other candidates exist there. "
          "Rank by relative living-area difference, bedrooms, full baths, construction year and distance. "
          "Sale price is not a ranking feature.")


def haversine_km(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, [a["latitude"], a["longitude"], b["latitude"], b["longitude"]])
    delta = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 6371.0088 * 2 * math.asin(min(1, math.sqrt(delta)))


def recommend_homes(path, property_id):
    """Selected home plus up to two similar homes. Raises KeyError for an unknown property ID."""
    with connect_readonly(path) as db:
        row = db.execute("SELECT * FROM boston_homes WHERE property_id=?", (property_id,)).fetchone()
        if row is None:
            raise KeyError(property_id)
        selected = dict(row)
        candidates = [dict(r) for r in db.execute(
            "SELECT * FROM boston_homes WHERE property_id<>? AND property_type=?",
            (property_id, selected["property_type"]))]
    # Different units in the same building are allowed, but are explicitly labelled.
    same_zip = [h for h in candidates if h["zip_code"] == selected["zip_code"]]
    pool = same_zip if len(same_zip) >= 2 else candidates
    for home in pool:
        distance = haversine_km(selected, home)
        area_diff = abs(home["living_area_sqft"] - selected["living_area_sqft"]) / selected["living_area_sqft"]
        bed_diff = abs(home["bedrooms"] - selected["bedrooms"])
        home["distance_km"] = round(distance, 3)
        home["similarity_score"] = (area_diff + .35*bed_diff
            + .15*abs(home["full_baths"] - selected["full_baths"])
            + .10*abs(home["year_built"] - selected["year_built"])/20 + .10*min(distance, 10))
        home["match_reason"] = (f"Same property type; {area_diff:.0%} area difference; "
                                f"{bed_diff} bedroom difference; {distance:.2f} km away.")
    pool.sort(key=lambda h: (h["similarity_score"], h["property_id"]))
    return {"selected": selected, "recommendations": pool[:2],
            "expanded_search": len(same_zip) < 2, "coordinate_note": COORDINATE_NOTE, "method": METHOD}
