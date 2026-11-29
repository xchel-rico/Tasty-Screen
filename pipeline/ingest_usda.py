"""Bronze: load the 3 SR Legacy CSV files we use into bronze.usda_* (all columns as text).

sample: the subset in sample_data/usda/ (only the foods of our dictionary).
full:   the official SR Legacy zip from FoodData Central. Its sha256 is checked (B3),
        so a changed file on the server stops the pipeline instead of silently
        changing the catalogue.
The catalogue is static reference data, so every run replaces the tables completely.
"""
import csv
import hashlib
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from pipeline.common import SAMPLE_DIR, connect, log_file, parse_args

from pipeline.sources import USDA_URL as URL, USDA_ZIP_SHA256 as ZIP_SHA256
TABLES = {"food.csv": "usda_food", "food_nutrient.csv": "usda_food_nutrient", "nutrient.csv": "usda_nutrient"}


def download(folder):
    data = urllib.request.urlopen(URL, timeout=120).read()
    if hashlib.sha256(data).hexdigest() != ZIP_SHA256:
        raise SystemExit("B3: SR Legacy zip checksum changed: check the source before continuing")
    zip_path = folder / "sr_legacy.zip"
    zip_path.write_bytes(data)
    with zipfile.ZipFile(zip_path) as z:
        for member in z.namelist():
            if Path(member).name in TABLES:
                (folder / Path(member).name).write_bytes(z.read(member))
    return folder


def load_csv(cur, path, table, batch):
    """COPY the CSV as text, adding the batch_id as first column."""
    with open(path, newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        cur.execute(f"TRUNCATE bronze.{table}")
        rows = 0
        with cur.copy(f"COPY bronze.{table} (batch_id, {', '.join(header)}) FROM STDIN") as copy:
            for record in reader:
                copy.write_row([batch] + [v if v != "" else None for v in record])
                rows += 1
    return rows


def main():
    args = parse_args(__doc__)
    with tempfile.TemporaryDirectory() as tmp, connect() as conn, conn.cursor() as cur:
        if args.mode == "sample":
            folder, origin = SAMPLE_DIR / "usda", "sample_data/usda"
        else:
            folder, origin = download(Path(tmp)), URL
        cur.execute("DELETE FROM bronze.ingestion_log WHERE batch_id = %s AND source = 'usda'", (args.batch,))
        print(f"USDA SR Legacy ({args.mode}) -> bronze.usda_*")
        for name, table in TABLES.items():
            rows = load_csv(cur, folder / name, table, args.batch)
            log_file(cur, args.batch, "usda", args.mode, origin, folder / name, rows)


if __name__ == "__main__":
    main()
