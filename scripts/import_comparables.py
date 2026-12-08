import argparse
from explorer.database import import_ames

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import actual Ames sales into SQLite for comparable queries.")
    parser.add_argument("--csv", default="data/raw/AmesHousing.csv")
    parser.add_argument("--db", default="data/housing.sqlite3")
    parser.add_argument("--replace", action="store_true", help="Explicitly replace only comparable_homes, preserving other tables.")
    args = parser.parse_args()
    print(f"Imported {import_ames(args.csv, args.db, replace=args.replace)} real home sales.")
