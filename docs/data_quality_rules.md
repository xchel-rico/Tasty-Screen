# Data quality rules

The rules the pipeline applies to the data. The codes (C1, F3, ...) are the ones used in the code comments.

When a rule fails, one of two things happens:

- reject: the clip is kept in `silver.rejected_clips` with the reason and does not reach gold. The run continues.
- stop: a dbt test or a Python check fails and the DAG stops. This is for errors in our own files, not in the source data.

## B. Ingestion (bronze)

`pipeline/ingest_cinepile.py` and `pipeline/ingest_usda.py`.

| Code | Rule | If it fails |
|---|---|---|
| B1 | Source rows are loaded without changes. `bronze.ingestion_log` keeps the rows and sha256 of each file. | |
| B2 | In full mode, CinePile is read at a fixed revision (`pipeline/sources.py`). | |
| B3 | In full mode, the sha256 of the USDA zip must match the one in `pipeline/sources.py`. | stop |
| B4 | `batch_id` has at most 40 characters and starts with the mode, e.g. `sample_2026-11-24`. | stop |

## C. Clips (`stg_cinepile_clips.sql`)

| Code | Rule | If it fails |
|---|---|---|
| C1 | CinePile has one row per question (about 32 per clip). We keep one row per clip. | stop (unique test) |
| C2 | All the rows of a clip must have the same title, movie, year, genre and texts. | reject |
| C3 | The link must contain a YouTube id of 11 characters. | reject |
| C4 | If the movie name is missing or the year is not between 1900 and 2100, we try to get it from the title "Title (YYYY) - ...". | reject if it is not in the title |
| C5 | The genre is the first one of the list. | |
| C6 | DESCRIBED uses only the `<visual descriptions>` lines. MENTION uses the subtitles. | |
| C7 | The movie name is read as text. | |


## F. Foods (`dbt/seeds/`, `stg_foods.sql`)

The dictionary has 46 foods, their aliases and a list of exclusion phrases (`food_exclusions.csv`).

| Code | Rule | If it fails |
|---|---|---|
| F1 | Each food has one of the 11 detector classes, so text and images use the same categories. | stop |
| F2 | Each alias points to a food of the dictionary, and no alias is repeated. Aliases and exclusions only have lowercase letters and spaces. | stop |
| F3 | Each `fdc_id` exists in USDA SR Legacy. | stop |
| F4 | Energy is nutrient 1008 (kcal) and protein is nutrient 1003 (g), per 100 g. | stop |

Decisions about the dictionary:

- Words like food, meal, drink or dinner are not foods.
- Foods without their own class (fries, bread, meat, pasta) go to `other food`. Croissant and pancake go to `cake-dessert`.
- For the images, any liquid in a bowl is labelled as soup. In text we only count words that name a soup (soup, broth, stew, chowder).
- `orange` is not an alias because it is often a colour. `turkey`, `ham` or `stew` are aliases even if they can mean something else.

## T. Food in text (`stg_text_refs.sql`)

| Code | Rule |
|---|---|
| T1 | MENTION only comes from subtitles and DESCRIBED only from visual descriptions. |
| T2 | Exclusion phrases ("couch potato", "piece of cake") are removed before searching. |
| T3 | Aliases are searched as whole words, without case, longest first ("hot chocolate" before "chocolate"). |
| T4 | One row per clip, food and type, with the number of times it appears. |
| T5 | `original_label` is the alias that appears most often in the clip. |

The search does not understand context, so MENTION can count a bit more than the real number.

## I. Weekly increment (`pipeline/ingest_cinepile.py`)

| Code | Rule |
|---|---|
| I1 | A clip is new if no other batch of the same mode has loaded it. |
| I2 | New clips are taken in the order of the md5 of their link, a mixed order that is always the same. |
| I3 | Each run loads at most `clips_per_run` clips (200 by default, 0 = all). |
| I4 | In full mode, the run prints a warning if CinePile has a new revision, but keeps reading the fixed one. |

Running the same batch again loads the same clips and replaces its rows.

## W. Star schema (`dbt/models/gold/`)

| Code | Rule | If it fails |
|---|---|---|
| W1 | Gold text facts are rebuilt from all current silver references for the selected mode. Repeated runs give the same rows; corrections and empty batches replace old results. | stop (text fact consistency test) |
| W2 | Each version of a detection method is one row of `dim_detection_method` (SCD type 2). | |
| W3 | Text results have confidence 1. | |
| W4 | Every food found in silver must reach the fact table. | stop |
| W5 | `scene_description` keeps the cleaned descriptions, not the raw text. | |
| W6 | If the clips of a movie have different genres, we keep the first one in alphabetical order. | |
| W7 | After changing the seeds and registering the current method version, a normal `dbt build` regenerates text facts for every batch. Gold retains the current text results, not older fact versions. | |
| W8 | A movie is identified by its name and year, so a remake is a different movie. | |
