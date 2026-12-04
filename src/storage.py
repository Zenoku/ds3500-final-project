from contextlib import closing
from src.database import get_connection

def get_zip_codes() -> list[str]:
    with closing(get_connection()) as conn:
        return [r[0] for r in conn.execute("SELECT DISTINCT zip_code FROM boston_homes ORDER BY zip_code")]
