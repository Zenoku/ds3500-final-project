"""Boston property routes, reusable by the combined app and standalone map."""
import os
import sqlite3
from pathlib import Path
from fastapi import APIRouter, FastAPI, HTTPException, Query
from explorer.database import connect_readonly
from explorer.property_map import recommend_homes

DB_PATH = Path(os.environ.get('BOSTON_DB_PATH', Path(__file__).resolve().parents[1] / 'data/boston.db'))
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
            return recommend_homes(db_path() if callable(db_path) else db_path, property_id)
        except KeyError:
            raise HTTPException(404, 'Property not found.')
        except sqlite3.Error:
            raise HTTPException(503, 'Boston database unavailable; run scripts.import_boston.')
    return router

app.include_router(build_boston_router(lambda: DB_PATH))
