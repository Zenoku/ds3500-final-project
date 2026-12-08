"""SQLite-backed property selection and explainable two-home recommendations."""
import math
import sqlite3
from fastapi import APIRouter, HTTPException, Query
from explorer.database import connect_readonly

FIELDS = "h.*, l.latitude, l.longitude"
JOIN = "comparable_homes h JOIN property_locations l ON h.source_id = l.source_id"
COORDINATE_NOTE = "Approximate property coordinates from AmesHousing::ames_geo, matched by PID; not surveyed locations."


def haversine_km(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, [a["latitude"], a["longitude"], b["latitude"], b["longitude"]])
    delta = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 6371.0088 * 2 * math.asin(min(1, math.sqrt(delta)))


def recommend_homes(path, source_id):
    with connect_readonly(path) as db:
        selected = db.execute(f"SELECT {FIELDS} FROM {JOIN} WHERE h.source_id = ?", (source_id,)).fetchone()
        if selected is None:
            raise KeyError(source_id)
        selected = dict(selected)
        candidates = [dict(row) for row in db.execute(f"SELECT {FIELDS} FROM {JOIN} WHERE h.source_id <> ?", (source_id,))]
    same = [home for home in candidates if home["neighborhood"] == selected["neighborhood"]]
    pool = same if len(same) >= 2 else candidates
    for home in pool:
        home["distance_km"] = round(haversine_km(selected, home), 3)
        home["area_difference_pct"] = round(100 * abs(home["living_area"] - selected["living_area"]) / selected["living_area"], 2)
        home["similarity_score"] = (
            abs(home["living_area"]-selected["living_area"]) / selected["living_area"]
            + .35 * abs(home["bedrooms"]-selected["bedrooms"])
            + .20 * abs(home["overall_quality"]-selected["overall_quality"])
            + .10 * abs(home["year_built"]-selected["year_built"]) / 20
            + .25 * (home["neighborhood"] != selected["neighborhood"]))
        home["match_reason"] = (
            f"{'Same' if home['neighborhood'] == selected['neighborhood'] else 'Different'} neighborhood; "
            f"{home['area_difference_pct']:.1f}% living-area difference; "
            f"{abs(home['bedrooms']-selected['bedrooms'])} bedroom difference; "
            f"{abs(home['overall_quality']-selected['overall_quality'])} quality-level difference.")
    pool.sort(key=lambda h: (h["similarity_score"], h["distance_km"], h["source_id"]))
    return {"selected": selected, "recommendations": pool[:2],
            "expanded_search": len(same) < 2, "coordinate_note": COORDINATE_NOTE,
            "method": "Prefer same neighborhood when at least two other mapped homes exist. Rank by weighted differences in living area, bedrooms, quality and year built; lower is closer. Distance breaks ties. Actual sale price is not used for ranking."}


def build_property_map_router(db_path):
    router = APIRouter(tags=["Property recommendation map"])

    @router.get("/properties")
    def properties(neighborhood: str = Query("", max_length=40)):
        try:
            with connect_readonly(db_path) as db:
                total = db.execute("SELECT COUNT(*) FROM comparable_homes").fetchone()[0]
                mapped = db.execute(f"SELECT COUNT(*) FROM {JOIN}").fetchone()[0]
                query, params = f"SELECT {FIELDS} FROM {JOIN}", []
                if neighborhood:
                    query += " WHERE h.neighborhood = ?"
                    params.append(neighborhood)
                homes = [dict(row) for row in db.execute(query + " ORDER BY h.source_id", params)]
            return {"total_homes": total, "mapped_homes": mapped, "count": len(homes),
                    "homes": homes, "coordinate_note": COORDINATE_NOTE}
        except sqlite3.Error:
            raise HTTPException(503, "Map data unavailable. Import comparable homes and run scripts.import_coordinates.")

    @router.get("/properties/{source_id}/recommendations")
    def recommendations(source_id: str):
        if not source_id.isdigit() or len(source_id) > 20:
            raise HTTPException(422, "Select a numeric Ames PID from /properties.")
        try:
            return recommend_homes(db_path, source_id)
        except KeyError:
            raise HTTPException(404, "Property not found or no matched coordinate is available.")
        except sqlite3.Error:
            raise HTTPException(503, "Map data unavailable. Run scripts.import_coordinates.")
    return router
