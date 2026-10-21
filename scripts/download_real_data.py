"""Download the real survey data for Model A into data/raw/ (RECS 2020, NHTS 2022 and the DESNZ 2026 factors). Public, no login."""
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
(OUT / "desnz2026_flat.xlsx").write_bytes(get("https://assets.publishing.service.gov.uk/media/6a6c9748862aaf18d9c62ac9/ghg-conversion-factors-2026-flat-format-revised.xlsx"))
print("saved RECS 2020, NHTS 2022 and DESNZ 2026 factors to", OUT)
