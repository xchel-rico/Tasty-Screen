"""Pinned versions of the sources, shared by the ingestion and scripts/make_sample.py."""

# CinePile on Hugging Face. Pinned so two runs read the same data (rule B2).
CINEPILE_REPO = "tomg-group-umd/cinepile"
CINEPILE_REVISION = "736ba64f5511f567e992bf95b2b158ffea047ebc"

# USDA FoodData Central SR Legacy. The sha256 stops the pipeline if the file changes (rule B3).
USDA_URL = "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip"
USDA_ZIP_SHA256 = "b80817294b8850530aaedf2e515c02593b1824f763a0ff356e5c2081643e6fd0"
