from src.database import get_connection

def get_zip_codes() -> list[str]:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT DISTINCT zip_code FROM houses ORDER BY zip_code"
        ).fetchall()
        return [r["zip_code"] for r in rows]
    finally:
        conn.close()
