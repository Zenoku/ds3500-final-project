"""Boston property routes, reusable by the combined app and standalone map."""
import os
import sqlite3
from pathlib import Path
from fastapi import APIRouter, FastAPI, HTTPException, Query
from person3.database import connect_readonly
from person3.property_map import haversine_km

DB_PATH = Path(os.environ.get('BOSTON_DB_PATH', Path(__file__).resolve().parents[1] / 'data/boston.sqlite3'))
app = FastAPI(title='Boston housing data preview')


def build_boston_router(db_path):
    router = APIRouter()
    @router.get('/boston/properties')
    def properties(property_type: str = Query('CD', pattern='^(CD|R1)$'), zip_code: str = Query('', pattern=r'^(|0[0-9]{4})$')):
        try:
            with connect_readonly(db_path() if callable(db_path) else db_path) as db:
                query = 'SELECT * FROM boston_homes WHERE property_type=?'
                params = [property_type]
                if zip_code:
                    query += ' AND zip_code=?'
                    params.append(zip_code)
                homes = [dict(row) for row in db.execute(query + ' ORDER BY property_id', params)]
            return {'count': len(homes), 'homes': homes}
        except sqlite3.Error:
            raise HTTPException(503, 'Boston database unavailable; run scripts.import_boston.')


    @router.get('/boston/properties/{property_id}/recommendations')
    def recommendations(property_id: str):
        if len(property_id) != 10 or not property_id.isdigit():
            raise HTTPException(422, 'Expected a 10-digit Boston property ID.')
        try:
            with connect_readonly(db_path() if callable(db_path) else db_path) as db:
                row = db.execute('SELECT * FROM boston_homes WHERE property_id=?', (property_id,)).fetchone()
                if row is None:
                    raise HTTPException(404, 'Property not found.')
                selected = dict(row)
                candidates = [dict(r) for r in db.execute(
                    'SELECT * FROM boston_homes WHERE property_id<>? AND property_type=?',
                    (property_id, selected['property_type']))]
            # Different units in the same building are allowed, but are explicitly labelled.
            same_zip = [h for h in candidates if h['zip_code'] == selected['zip_code']]
            pool = same_zip if len(same_zip) >= 2 else candidates
            for home in pool:
                distance = haversine_km(selected, home)
                area_diff = abs(home['living_area_sqft']-selected['living_area_sqft'])/selected['living_area_sqft']
                home['distance_km'] = round(distance, 3)
                home['similarity_score'] = (area_diff + .35*abs(home['bedrooms']-selected['bedrooms'])
                    + .15*abs(home['full_baths']-selected['full_baths'])
                    + .10*abs(home['year_built']-selected['year_built'])/20 + .10*min(distance, 10))
                home['match_reason'] = f"Same property type; {area_diff:.0%} area difference; {abs(home['bedrooms']-selected['bedrooms'])} bedroom difference; {distance:.2f} km away."
            pool.sort(key=lambda h: (h['similarity_score'], h['property_id']))
            return {'selected': selected, 'recommendations': pool[:2], 'expanded_search': len(same_zip) < 2,
                    'method': 'Prefer same ZIP code and require same property type. Rank by area, bedrooms, full baths, year built and distance. Sale price is not a ranking feature.'}
        except sqlite3.Error:
            raise HTTPException(503, 'Boston database unavailable; run scripts.import_boston.')
    return router

app.include_router(build_boston_router(lambda: DB_PATH))
