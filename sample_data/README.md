# Offline sample

A small, versioned copy of the sources, so the pipeline runs in `sample` mode without network access or a Hugging Face account.

```bash
python -m pipeline.ingest_cinepile --mode sample --batch sample_test
```

The Airflow DAG uses this folder when `mode = sample`, which is the default.

## Contents

| File | Rows | sha256 |
|---|---|---|
| `cinepile/cinepile_sample.parquet` | 1,754 (54 clips) | `012ca29ac4ce89c3131d638eb90248f5a85494a8669ef5163a3cf14365064cb9` |
| `cinepile/sample_clips.csv` | 54 | `3fac5d42f1503ecd8ba034269f674c5e5d53377494b5c85d9b873de31b62313e` |
| `usda/food.csv` | 46 | `401f5bd5b1b22b7c30f02d20749608e7e6b354e064b7397f8c1a847612b928f8` |
| `usda/food_nutrient.csv` | 4,657 | `6901017512bc3c3485d60a3c4ada05882ea7c9502d6bcede8e44f50989a7771a` |
| `usda/nutrient.csv` | 474 | `466ab9d011094cc1ad8d939b246693988b56817c42d0e40a98820723695c6084` |
| `usda/food_category.csv` | 28 | `a8e05c18cf010d44303f2a02765637a21f9ad621f90b4f811ab4a4a436cfedd9` |

## How it was built

`scripts/make_sample.py` **chooses the clips and builds every file** from pinned inputs only:

| Input | Pinned by | In the repository |
|---|---|---|
| CinePile v2 Parquet files | revision `736ba64f5511f567e992bf95b2b158ffea047ebc` in `pipeline/sources.py` | no (gated, downloaded from Hugging Face) |
| `FoodData_Central_sr_legacy_food_csv_2018-04.zip` | sha256 `b80817294b8850530aaedf2e515c02593b1824f763a0ff356e5c2081643e6fd0` in `pipeline/sources.py` | no (downloaded from FoodData Central) |
| Food aliases and exclusion phrases (to choose the food clips) | `dbt/seeds/food_aliases.csv`, `dbt/seeds/food_exclusions.csv` | yes |
| Foods to keep from USDA | `dbt/seeds/food_dictionary.csv` | yes |
| Random choices | seed 42 | yes |

To rebuild it, accept CinePile's conditions on Hugging Face, set `HF_TOKEN`, and run from the repository root:

```bash
python scripts/make_sample.py
```

The script downloads what is not already cached. `--usda-zip <path>` uses a local copy of the zip, which is still checked against its sha256. `--out <folder>` writes to another folder, so the result can be compared with the versioned files. On 2026-11-28, after the dictionary moved to the 11 detector classes and gained Soup, two runs in the Python container gave the same six files, byte for byte.

### How the 54 clips are chosen

`sample_clips.csv` is an output: it lists the chosen clips and their role.

1. **4 edge cases**, one per combination, taken from the clips without `movie_name`:
   1. `year = -1`; the title contains `(YYYY)`, so name and year can be recovered.
   2. `year = -1`; the title has no year, so the clip is rejected.
   3. Valid year; the name can be recovered from the title.
   4. Valid year; the title has no year, so the clip is rejected.
2. **40 food clips:** a food alias in the `<visual descriptions>` lines of `movie_scene`, after removing the exclusion phrases. It is the same rule the pipeline uses for `DESCRIBED`. 587 of the 9,396 CinePile clips match.
3. **10 control clips:** no food alias in the visual descriptions.

Food and control clips are sampled with seed 42 from the clips sorted by link, so the result does not depend on the file order.

**CinePile:** the file keeps the same 15 columns and **every question row** of each clip, so the deduplication rule (C1) is exercised.

**USDA SR Legacy:** `food.csv` and `food_nutrient.csv` keep only the 46 foods of `dbt/seeds/food_dictionary.csv`. `nutrient.csv` and `food_category.csv` are complete.

**Visual step:** the clips are chosen from the text only. The local sample can be prepared once by downloading their frames with the vision download script and then running `scripts/prepare_sample_visual_manifest.py` for each desired batch. This is a manual preparation step; Airflow reads the resulting manifests and does not invoke the download scripts. A clip whose video is unavailable has no frames and is reported separately.

## Licences

- **CinePile** (tomg-group-umd/cinepile) is licensed under **CC BY-NC-SA 4.0**, as stated in its dataset card. It is a gated dataset: users agree to non-commercial use only. The sample is redistributed here for non-commercial, educational use, with attribution and under the same licence.
- **USDA FoodData Central** data is in the **public domain** (U.S. Government work, CC0).
