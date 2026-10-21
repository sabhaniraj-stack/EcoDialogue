"""Download the real survey data for Model A into data/raw/ (RECS 2020 and NHTS 2022). Public, no login."""
import io
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import quote

OUT = Path("data/raw")
UA = {"User-Agent": "Mozilla/5.0"}


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA)) as r:
        return r.read()


OUT.mkdir(parents=True, exist_ok=True)
base = "https://www.eia.gov/consumption/residential/data/2020"
(OUT / "recs2020_public_v7.csv").write_bytes(get(f"{base}/csv/recs2020_public_v7.csv"))
(OUT / "recs2020_codebook.xlsx").write_bytes(get(f"{base}/xls/{quote('RECS 2020 Codebook for Public File - v7.xlsx')}"))
zipfile.ZipFile(io.BytesIO(get("https://nhts.ornl.gov/assets/2022/download/csv.zip"))).extractall(OUT / "nhts2022")
print("saved RECS 2020 and NHTS 2022 to", OUT)
