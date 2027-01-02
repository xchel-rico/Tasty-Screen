# Tasty Screen

Tasty Screen looks at food in movies. It collects food mentioned in subtitles, food described in scenes and food detected in video frames, and stores everything in a PostgreSQL star schema.

This repository contains the data pipeline and the analytical model. The training of the food detector is documented separately in [`vision/`](vision/README.md).

## Quick start

You only need Docker with Docker Compose v2. Python, PostgreSQL, Airflow and dbt all run in containers.

```bash
cp .env.example .env          # then set POSTGRES_PASSWORD (see Configuration)
docker compose up -d --build --wait
```

1. Open Airflow at `http://localhost:8080`. The user is `admin`; [airflow/README.md](airflow/README.md) explains where to find the password.
2. Put the [model weights](#model) in place, unpause `weekly_pipeline` and trigger it with `mode = sample`. The sample metadata is included in the repository; visual processing downloads its clips from YouTube and requires network access.
3. Run the [business queries](#business-questions-and-results).

The [getting started notebook](getting_started.ipynb) also illustrates a manual visual workflow for the sample.

## Architecture

There are three sources of evidence. CinePile gives the text of each clip (subtitles and scene descriptions), USDA gives the list of canonical foods, and the video frames give what the detector sees on screen.

![Architecture](docs/architecture.png)

The warehouse follows the medallion architecture:

- **Bronze**: the data as it was downloaded, loaded by Python and never modified. Frame images and the raw detector output also stay on disk.
- **Silver**: built by dbt. Clips are cleaned and deduplicated, and food is found in the text and normalised to canonical foods. Rows that break a rule are not deleted; they keep the reason they were rejected.
- **Gold**: built by dbt. This is the star schema used by the analytical queries.

Airflow runs all the steps once a week, and every service runs in Docker Compose.

The detector is trained outside the pipeline (see [vision/](vision/README.md)). We pre-labelled frames with a YOLO model, annotated them in Roboflow and fine-tuned RF-DETR there on our 11 food classes. The pipeline does not call Roboflow: Airflow runs the exported model on the CPU.

## Data model

![Star schema](docs/star_schema.png)

The central table is `fact_food_reference`, with five dimensions:

- `dim_movie`
- `dim_scene`
- `dim_food`
- `dim_food_category`
- `dim_detection_method`

**Grain:** one row per food, scene, evidence type and version of the detection method. There are three evidence types:

- `MENTION`: found in the subtitles
- `DESCRIBED`: found in the scene description
- `VISUAL`: detected in the video frames

Text tells us the exact food ("beer"), but the detector only knows the category ("alcoholic drink"). That is why visual rows have `food_key` NULL, while every row has a `food_category_key`. If the same food appears several times at the same grain, the row stores it in `occurrence_count`. Detection methods are versioned, so when the text matcher or the model changes we can still tell which version produced each result.

Gold also has two detail tables for the visual evidence: `frame` (one row per extracted frame) and `frame_detection` (one row per bounding box). `fact_food_reference` is built from them. Several boxes of the same category in one frame count once, and positive frames at most three seconds apart are counted as the same appearance (rule `presence3s-v1`). This is an approximation, not object tracking. All columns are described in the [data dictionary](docs/data_dictionary.md).

### Serving layer

`web_category_frames` is not part of the star schema. It is the table the website reads from: one row per box found by the current detector version, with the frame, its category, the movie, the clip and the box. It only joins tables that are already in gold (`frame_detection`, `frame`, `dim_scene`, `dim_movie`, `dim_food_category` and `dim_detection_method`). It adds three things:

- a URL-friendly category name (`hot dog` → `hot-dog`),
- the box as a fraction of the image (0 to 1), so the page can draw it at any size,
- the name of the image file in the website bucket (`frames/<sha256>.jpg`). The name comes from the image content, so the same image is never uploaded twice.

Frames without food are left out. dbt tests check the table before anything is published: every box has to fit inside its image and every category has to be one of the 11 known ones. The files the website reads are described in [examples/website/README.md](examples/website/README.md).

## Weekly pipeline

The `weekly_pipeline` DAG (`airflow/dags/weekly_pipeline.py`) runs once a week. It starts paused and can also be triggered by hand.

![Airflow DAG run](docs/airflow_dag.png)

- **Bronze (Python):** `ingest_cinepile` and `ingest_usda` load the two sources. `prepare_visual_frames` downloads the batch’s clips and extracts frames; `ingest_visual` runs the detector on those frames and saves the result in `bronze.visual_batches`. `bronze.ingestion_log` keeps track of the loaded files.
- **Silver (dbt):** `dbt_silver` loads the seeds (food dictionary, aliases, categories) and builds the cleaned models. Rejected clips end up in `silver.rejected_clips`.
- **Gold (dbt):** `dbt_gold` builds the star schema, the frame tables, the view `gold.current_food_references` and the website table `gold.web_category_frames`.
- **Website:** `publish_site` reads `gold.web_category_frames` and writes the files the website reads: the frames with food and the JSON files described in [examples/website/README.md](examples/website/README.md). With `WEB_BUCKET` set it uploads them to the cloud bucket; without it, it writes them to `data/web/`. A frame that is already there is not uploaded again.

Both dbt tasks run `dbt build`, which runs the tests together with the models (`unique`, `not_null`, `relationships`, `accepted_values` and our own tests in `dbt/tests/`). If a test fails, the DAG stops. The cleaning rules are listed in [docs/data_quality_rules.md](docs/data_quality_rules.md), and [`tests/`](tests/README.md) has some extra Python tests.

The dbt lineage graph below shows how the bronze sources (green) and the seeds go through silver into gold, and which tests check each model.

![dbt lineage graph](docs/dbt_dag.png)

**Parameters**

- `mode`: `sample` (default) uses the small sample in [`sample_data/`](sample_data/README.md), 54 clips and 46 foods. `full` downloads CinePile from Hugging Face and the USDA zip, and needs `HF_TOKEN`.
- `clips_per_run`: CinePile hardly changes, so each run only loads the next 200 clips that are not in the warehouse yet (`0` loads all of them). See [rules I1–I4](docs/data_quality_rules.md#i-weekly-increment-pipelineingest_cinepilepy).

**Running it again.** Every run writes its rows under a batch id `<mode>_<date>`, for example `sample_2026-11-24`. Running the same day again replaces that batch instead of adding duplicates, and gold is rebuilt from silver. Gold holds one mode at a time. If you change the seeds, read [rule W7](docs/data_quality_rules.md#w-star-schema-dbtmodelsgold).

**Visual step.** After CinePile ingestion, `prepare_visual_frames` downloads each clip in the current batch, extracts one frame every two seconds (excluding the final ten seconds), and writes images under `data/bronze/images/<mode>/<batch_id>/` and a list at `data/bronze/frame_manifests/<batch_id>.json` ([example](examples/visual_frames.json)). It removes downloaded videos and reuses completed clip frames on retry. Unavailable clips are reported and skipped; if all clips fail, the task fails. To retry skipped clips, clear and rerun the frame preparation task and its downstream tasks for that batch. A batch with no new clips skips visual processing. YouTube access and sufficient local disk space are required even in sample mode. `ingest_visual` uses the manifest and `vision/models/weights.pt`, which is not in Git ([download](#model)); a missing model fails the task. For each clip, dbt keeps only the latest visual batch, so its manifest must include all extracted frames. To run the detector without Airflow, see [vision/README.md](vision/README.md#run-inference-outside-the-dag).

The same steps can also be run by hand from the Python container. The batch id must start with the mode, because that is how dbt picks the rows:

```bash
docker compose exec python python -m pipeline.ingest_cinepile --mode sample --batch sample_test
docker compose exec python python -m pipeline.ingest_usda --mode sample --batch sample_test
docker compose exec python dbt build --project-dir dbt --profiles-dir dbt --vars '{"mode": "sample"}'
```

## Configuration

Everything is set in `.env`, which you copy from [`.env.example`](.env.example). It is ignored by Git, and no other file needs to be edited.

| Variable | Default | What it does |
|---|---|---|
| `POSTGRES_DB`, `POSTGRES_USER` | `tasty_screen` | Name and user of the warehouse database |
| `POSTGRES_PASSWORD` | example value | Warehouse password; choose your own |
| `POSTGRES_PORT` | `5432` | Port of the warehouse on your machine; change it if 5432 is taken |
| `AIRFLOW_PORT` | `8080` | Port of the Airflow web interface |
| `AIRFLOW_DB_PASSWORD` | example value | Password of the database Airflow uses for itself |
| `LOCAL_UID`, `LOCAL_GID` | `1000` | On Linux/WSL, the output of `id -u` and `id -g`, so files written by the containers belong to you |
| `HF_TOKEN` | empty | Hugging Face token, only needed for `mode = full` |
| `VISUAL_CONFIDENCE` | `0.40` | Minimum confidence for a detection; restart Airflow after changing it |
| `WEB_BUCKET` | empty | Bucket for the website files. Empty: `publish_site` writes them to `data/web/` |
| `WEB_PUBLIC_URL` | empty | Public address of that bucket; the image links in the JSON start with it |
| `S3_ENDPOINT_URL`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | empty | Endpoint and keys of the S3-compatible storage (Cloudflare R2) |

Compose starts four containers: `python` (for running scripts and dbt by hand), `postgres` (the warehouse), `airflow`, and `airflow-postgres` (Airflow's own database). Ports are only open on localhost. Changing a password in `.env` does not change it in a database that already exists.

**Dependencies.** Python 3.12.16, Airflow 3.3.2 and dbt-core 1.12. Exact versions are pinned in [`requirements.txt`](requirements.txt). The model's dependencies are in [`inference/requirements.txt`](inference/requirements.txt), and the training ones in [`vision/requirements.txt`](vision/requirements.txt).

### Useful commands

```bash
docker compose ps                                              # are the containers running?
docker compose logs -f airflow                                 # follow the Airflow logs
docker compose exec python python scripts/check_warehouse.py   # row counts of the gold tables
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'   # open psql
docker compose down                                            # stop; the data is kept
docker compose down --volumes                                  # stop and DELETE all data
```

To use pgAdmin or another client, connect to `127.0.0.1` on `POSTGRES_PORT` with the user and password from `.env`. From inside a container, the host is `postgres` and the port `5432`.

## Business questions and results

The queries are in `sql/03_business_queries.sql` and read the `gold` schema. After a pipeline run:

```bash
docker compose exec postgres sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /sql/03_business_queries.sql'
```

They answer:

1. Which food categories are shown on screen most often?
2. Which foods are mentioned most often in dialogue?
3. In which scenes is the same food both mentioned and shown?
4. Which genres have the most food references per 100 scenes?
5. Which food categories appear in the most genres?
6. Which movies have the most food references?
7. Are drinks shown more often than solid food?

Q1, Q3 and Q7 use the `VISUAL` evidence, so they are empty until the detector has run.

### Results on the sample run

These are the results of `sql/03_business_queries.sql` after a run with `mode = sample`, including the visual step on the sample frames.

**Q1 (top):** the food categories with the most appearances on screen. Pizza, soup and bottled soft drinks are the most visible. The model detects more pizza than there really is on screen, so the pizza count is too high.
**Q2 (bottom):** the canonical foods most mentioned in the subtitles. Cake, pie and soup come first.

![Q1 and Q2 results](docs/queries1.jpeg)

**Q3 (top):** the clips where the same category is both mentioned in the text and detected in the frames, with the foods that were mentioned (for example "Beer" and an alcoholic drink on screen in *Jackass Presents: Bad Grandpa*).
**Q4 (bottom):** food references per 100 scenes for each genre. Biography and Animation have the highest rate, but the sample only has a few scenes per genre.

![Q3 and Q4 results](docs/queries2.jpeg)

**Q5 (top):** in how many genres each food category appears. Pizza is the most widespread (8 genres).
**Q6 (bottom):** the movies with the most food references, with the number of distinct foods, categories and scenes with food. *Julie & Julia* is first with 56 references.

![Q5 and Q6 results](docs/queries3.jpeg)

**Q7:** appearances on screen of solid food against beverages. Solid food appears about six times more often (327 against 55).

![Q7 results](docs/queries4.jpeg)

`sql/01_ddl_star_schema.sql` and `sql/02_dml_sample_data.sql` are the star schema and the made-up example rows from Project 1. We kept them for reference; the pipeline does not use them.

## Repository contents

| Path | Contents |
|---|---|
| `compose.yaml`, `Dockerfile`, `.env.example`, `requirements.txt` | Docker setup and pinned dependencies |
| [`airflow/`](airflow/README.md) | Airflow image and the `weekly_pipeline` DAG |
| `pipeline/` | Python code that loads bronze: one module per source, plus the detector code |
| `inference/` | Dependencies for running the model on CPU |
| `dbt/` | Silver and gold models, seeds, tests and YAML documentation |
| [`sample_data/`](sample_data/README.md) | Small offline sample of CinePile and USDA |
| `sql/` | Project 1 schema and the business queries |
| `scripts/` | Helper scripts: rebuild the sample, prepare frames for the sample, build the sample website data, check the warehouse |
| [`tests/`](tests/README.md) | Extra Python tests |
| `docs/` | Diagrams, [data dictionary](docs/data_dictionary.md), [data quality rules](docs/data_quality_rules.md), [frame dataset](docs/frame_dataset.md) |
| [`vision/`](vision/README.md) | Detector project: choosing frames, annotation and training |
| [`getting_started.ipynb`](getting_started.ipynb) | Guided first run on the sample |
| `examples/` | Example list of frames for the visual step, and [sample website data](examples/website/README.md) |

## Project status

- **Done:** the weekly Airflow DAG with text and visual evidence, the offline sample, the business queries, the getting started notebook and the publication of the website data to a public Cloudflare R2 bucket (379 boxes in 214 frames on the sample run; a second run uploads no image again).
- **Manual step:** downloading the clips and extracting the frames is not yet a task of the DAG. It runs on our own machine, because YouTube blocks downloads from data-centre addresses; section 7 of the [notebook](getting_started.ipynb) shows how to do it.
- **Known limitations:** the confidence threshold (0.40) was not tuned on the validation set, and the detector sees more pizza than there really is (see Q1). The rarest classes (burger, hot dog, salad, soup) have few training examples, and the three drink classes are often confused with each other.

## Data sources

- [CinePile](https://huggingface.co/datasets/tomg-group-umd/cinepile): movies, clips, subtitles and scene descriptions
- [USDA FoodData Central, SR Legacy](https://fdc.nal.usda.gov/download-datasets): the canonical list of foods
- Our own annotated frames, used to train the detector

The datasets and movie frames are not included in this repository.

## Model

The detector checkpoint is not in Git. Download `weights.pt` (122 MB) from [Google Drive](https://drive.google.com/drive/folders/1dp0n5XDfL_k1tWs-5L38uc9EVz68VZuX?usp=sharing) and save it as `vision/models/weights.pt`. Only the visual step needs it.

## Team

| Member | Contribution |
|---|---|
| Xchel RICO VILLA | 34% |
| Bao Huy TRAN | 33% |
| Mohamad CHEHAB | 33% |
