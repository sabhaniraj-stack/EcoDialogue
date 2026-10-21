"""Download D1 (Individual Carbon Footprint Calculation) from Kaggle into data/raw/."""
import io
import urllib.request
import zipfile
from pathlib import Path

URL = "https://www.kaggle.com/api/v1/datasets/download/dumanmesut/individual-carbon-footprint-calculation"
OUT = Path("data/raw")

OUT.mkdir(parents=True, exist_ok=True)
with urllib.request.urlopen(URL) as r:
    zf = zipfile.ZipFile(io.BytesIO(r.read()))
zf.extract("Carbon Emission.csv", OUT)
(OUT / "Carbon Emission.csv").replace(OUT / "d1_carbon_emission.csv")
print("saved", OUT / "d1_carbon_emission.csv")
