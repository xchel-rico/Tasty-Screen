# Data dictionary

## Human-annotated Roboflow images

`bronze.annotated_images` stores the dataset version, split, original filename,
image bytes, SHA-256, dimensions and JSON annotations. Images with no boxes are
retained. `gold.dim_annotated_image` contains the image metadata without the
binary image. `gold.fact_food_annotation` contains one row per human-drawn box,
with image and food-category keys; its `x`, `y`, `width` and `height` values are
normalized YOLO centre coordinates. These rows are separate from visual model
predictions and do not enter `fact_food_reference` or the research statistics.

Star schema of the gold layer (PostgreSQL). DDL: [`sql/01_ddl_star_schema.sql`](../sql/01_ddl_star_schema.sql).

![Star schema](star_schema.png)

## fact_food_reference

**Grain:** one row per canonical food or visual category × scene × evidence type × detection-method version.

| Column | Type | Description |
|---|---|---|
| `food_reference_key` | BIGINT, PK | Surrogate key |
| `movie_key` | INT, FK → dim_movie | Movie |
| `scene_key` | INT, FK → dim_scene | Scene (CinePile clip) |
| `food_key` | INT, FK → dim_food, nullable | Canonical food. NULL for `VISUAL` rows |
| `food_category_key` | INT, FK → dim_food_category | Food category. Always filled |
| `method_key` | INT, FK → dim_detection_method | Detection method and version |
| `reference_type` | VARCHAR(10) | `MENTION` (subtitles), `DESCRIBED` (scene description), `VISUAL` (detector) |
| `original_label` | VARCHAR(100) | Raw phrase or detector class before normalisation |
| `occurrence_count` | INT | Mentions, or merged visual appearances, in the scene |
| `avg_confidence` | DECIMAL(4,3) | Mean confidence (1.0 for exact text matches) |
| `max_confidence` | DECIMAL(4,3) | Highest confidence in the scene |
| `first_seen_sec` | INT, nullable | Second of the clip where the food first appears (visual only) |
| `batch_id` | VARCHAR(40) | Processing batch, for lineage |

## dim_movie — SCD Type 1

| Column | Type | Description |
|---|---|---|
| `movie_key` | INT, PK | Surrogate key |
| `source_movie_name` | VARCHAR(255) | `movie_name` as in CinePile |
| `movie_title` | VARCHAR(255) | Cleaned title |
| `release_year` | SMALLINT | Release year |
| `decade` | VARCHAR(5) | Derived, e.g. `1990s` |
| `genre` | VARCHAR(50) | Primary genre |

Corrections overwrite the old value; the analysis needs the best-known metadata, not its history. There is no separate date dimension because the source only provides a year.

## dim_scene — static

| Column | Type | Description |
|---|---|---|
| `scene_key` | INT, PK | Surrogate key |
| `clip_link` | VARCHAR(255) | `yt_clip_link`, natural key of the clip |
| `clip_title` | VARCHAR(255) | `yt_clip_title` |
| `movie_key` | INT | Movie the clip belongs to |
| `scene_description` | TEXT, nullable | `movie_scene` text |
| `subtitle_text` | TEXT, nullable | Clip subtitles |
| `n_frames_sampled` | INT, nullable | Frames extracted (NULL if not processed visually) |

A published clip never changes; new clips are inserted as new rows.

## dim_food_category — SCD Type 1

| Column | Type | Description |
|---|---|---|
| `food_category_key` | INT, PK | Surrogate key |
| `food_category` | VARCHAR(60) | One of the 11 detector classes |
| `is_beverage` | BOOLEAN | True for the three drink categories |

The list comes from the seed `food_categories.csv`. Text and visual evidence use the same categories, so they can be compared (Q3).

We did not add generic rows such as "alcoholic drink (any)" to `dim_food`. They would have no `fdc_id` and no nutrients, would count as extra foods in Q6, and would mix two levels of detail in the same dimension.

## dim_food — SCD Type 1

| Column | Type | Description |
|---|---|---|
| `food_key` | INT, PK | Surrogate key |
| `food_category_key` | INT, FK → dim_food_category | Category of the food |
| `source_food_id` | VARCHAR(20) | `fdc_id` in SR Legacy |
| `canonical_food_name` | VARCHAR(150) | Normalised name |
| `food_category` | VARCHAR(60) | Category name, repeated here for convenience |
| `meal_type` | VARCHAR(20), nullable | meal, snack, dessert, drink |
| `is_beverage` | BOOLEAN | True for drinks |
| `energy_kcal_100g` | DECIMAL(7,2), nullable | Energy per 100 g (SR Legacy) |
| `protein_g_100g` | DECIMAL(6,2), nullable | Protein per 100 g (SR Legacy) |

Catalogue corrections overwrite; SR Legacy is a frozen release, so changes only fix errors.

## dim_detection_method — SCD Type 2

| Column | Type | Description |
|---|---|---|
| `method_key` | INT, PK | Surrogate key |
| `method_name` | VARCHAR(30) | `subtitle_match`, `description_match`, `yolo_detector` |
| `model_name` | VARCHAR(50), nullable | e.g. YOLO fine-tuned |
| `model_version` | VARCHAR(20) | v1, v2, … |
| `confidence_threshold` | DECIMAL(4,3) | Minimum confidence accepted |
| `valid_from` | DATE | Start of validity |
| `valid_to` | DATE, nullable | End of validity; NULL if current |
| `is_current` | BOOLEAN | Current-version flag |

Retraining the detector or changing the threshold adds a new row. Facts keep the version that produced them, so results are reproducible and versions can be compared.

## frame — Type 1

dbt builds this table from validated frames for accepted scenes, including frames
without detections. Its keys are deterministic text hashes; the standalone DDL
uses integer identity keys instead. Frame files remain on the filesystem.

| Column | Type | Description |
|---|---|---|
| `frame_id` | TEXT, PK | Hash of scene, path, timestamp and image checksum |
| `scene_key` | TEXT, FK → dim_scene | Scene (CinePile clip) |
| `timestamp_sec` | NUMERIC | Second where the frame appears in the clip |
| `image_path` | TEXT | Local image path |
| `image_sha256` | TEXT | Checksum of image contents |
| `width` | INTEGER | Image width in pixels |
| `height` | INTEGER | Image height in pixels |

## frame_detection — Type 1

One row per detected bounding box and detector version. `x` and `y` are the
upper-left corner in pixels; `w` and `h` are its width and height in pixels.
Join to visual facts through the frame's scene, category and method keys.

| Column | Type | Description |
|---|---|---|
| `detection_id` | TEXT, PK | Hash of frame, method and detection position |
| `frame_id` | TEXT, FK → frame | Frame |
| `food_category_key` | TEXT, FK → dim_food_category | Detected category |
| `method_key` | TEXT, FK → dim_detection_method | Detection method and version |
| `confidence` | NUMERIC | Detector confidence from 0 to 1 |
| `x` | NUMERIC | Upper-left x coordinate |
| `y` | NUMERIC | Upper-left y coordinate |
| `w` | NUMERIC | Bounding box width |
| `h` | NUMERIC | Bounding box height |
| `batch_id` | TEXT | Visual processing batch |

## web_category_frames — serving model

Built by dbt from `frame_detection`, `frame`, `dim_scene`, `dim_movie`,
`dim_food_category` and the current row of `dim_detection_method`. One row per
detection; frames without detections are left out. The `publish_site` task
turns it into the JSON files the website reads (`examples/website/README.md`).

| Column | Type | Description |
|---|---|---|
| `detection_id` | TEXT | Detection (FK → frame_detection) |
| `frame_id` | TEXT | Frame, used as the stable `id` on the website |
| `category_slug` | TEXT | Category name with spaces as hyphens (`hot dog` → `hot-dog`) |
| `category_name` | TEXT | Category name from the seed |
| `is_beverage` | BOOLEAN | From the seed |
| `movie`, `year` | TEXT, INTEGER | Movie title and release year |
| `clip_link` | TEXT | YouTube clip |
| `timestamp_sec` | NUMERIC | Second of the clip |
| `image_path` | TEXT | Path of the frame in bronze |
| `image_sha256` | TEXT | Checksum of the image |
| `image_key` | TEXT | Key in the website bucket, `frames/<sha256>.jpg`; named by content so a frame is uploaded once |
| `width`, `height` | INTEGER | Image size in pixels |
| `confidence` | NUMERIC | Detector confidence, rounded to 3 decimals |
| `box_x`, `box_y` | NUMERIC | Upper-left corner as a fraction of the image (0–1) |
| `box_width`, `box_height` | NUMERIC | Box size as a fraction of the image (0–1) |
| `model_version` | TEXT | Detector version that produced the box |
