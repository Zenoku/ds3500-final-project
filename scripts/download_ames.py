"""Download the team's exact chosen Kaggle dataset, without embedding credentials."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import requests

URL = "https://www.kaggle.com/api/v1/datasets/download/shashanknecrothapa/ames-housing-dataset"

if __name__ == "__main__":
    response = requests.get(URL, timeout=60)
    response.raise_for_status()
    try:
        with ZipFile(BytesIO(response.content)) as archive:
            content = archive.read("AmesHousing.csv")
    except Exception as error:
        raise RuntimeError("Kaggle did not return the expected dataset ZIP. Download it manually from the URL in docs/PERSON3.md.") from error
    path = Path("data/raw/AmesHousing.csv")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(f"{path} already exists; it was not overwritten.")
    path.write_bytes(content)
    print(f"Downloaded {path} ({len(content):,} bytes)")
