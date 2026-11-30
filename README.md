# Tasty Screen

Tasty Screen is a data-modeling project for analyzing food references in movies. It brings together food mentioned in subtitles, described in scenes, and detected in video frames within a PostgreSQL star schema.

This repository holds the data pipeline and the analytical model, with local visual inference. The food detector's annotation, training and evaluation are described in [`vision/`](vision/README.md). What is done and what is still planned is listed in [Project status](#project-status).

## Repository contents

```text
.
├── .env.example
├── .dockerignore
├── compose.yaml
├── Dockerfile
├── README.md
├── requirements.txt
├── airflow/
│   ├── Dockerfile
│   ├── README.md
│   └── dags/weekly_pipeline.py
├── pipeline/
│   ├── common.py
│   ├── sources.py
│   ├── bronze.sql
│   ├── ingest_cinepile.py
│   └── ingest_usda.py
├── dbt/
│   ├── dbt_project.yml
│   ├── profiles.yml
│   ├── macros/
│   ├── seeds/
│   ├── tests/
│   └── models/
│       ├── sources.yml
│       ├── silver/
│       └── gold/
├── sample_data/
│   ├── README.md
│   ├── cinepile/
│   └── usda/
├── scripts/
│   ├── check_warehouse.py
│   └── make_sample.py
├── docs/
│   ├── architecture.png
│   ├── star_schema.png
│   ├── data_dictionary.md
│   └── data_quality_rules.md
├── sql/
│   ├── 01_ddl_star_schema.sql
│   ├── 02_dml_sample_data.sql
│   └── 03_business_queries.sql
└── vision/
    ├── README.md
    ├── compose.yaml
    ├── .env.example
    ├── .dockerignore
    ├── .gitignore
    ├── Dockerfile
    ├── requirements.txt
    └── configs/
        ├── dataset.yaml
        └── train.yaml
```

| File | Description |
|---|---|
| `compose.yaml` | Runs the Python environment, warehouse PostgreSQL, local Airflow, and a separate Airflow metadata PostgreSQL |
| `Dockerfile` | Builds the Python 3.12 data engineering development image |
| `.dockerignore` | Excludes credentials, local environments, and datasets from image builds |
| `.env.example` | Example local database credentials and host port |
| `requirements.txt` | Pinned Python dependencies for ingestion, text matching, video downloads, and dbt |
| `airflow/` | Airflow image and the paused `weekly_pipeline` DAG |
| `pipeline/` | Bronze ingestion: one Python module per source, `bronze.sql` (creates the `bronze` schema), `sources.py` (pinned source versions) and shared helpers |
| `dbt/models/silver/` | Cleaned clips, foods and text references, plus the rejected clips (schema `silver`) |
| `dbt/models/gold/` | Star schema and the `current_food_references` serving view (schema `gold`) |
| `dbt/seeds/` | Versioned food dictionary, aliases, exclusion phrases and detection methods |
| `dbt/tests/` | Custom data tests for the quality rules |
| `sample_data/` | Versioned offline sample of CinePile and USDA SR Legacy for `mode=sample` |
| `scripts/make_sample.py` | Rebuilds `sample_data/` from pinned versions of the full sources |
| `scripts/check_warehouse.py` | Reads the `gold` table counts using the standard PostgreSQL environment variables |
| `docs/data_quality_rules.md` | Cleaning, validation and integration rules |
| `vision/` | Independent model-training project with its own Compose file, Dockerfile, dependencies, and configuration |
| `sql/01_ddl_star_schema.sql` | Project 1 DDL of the star schema, kept as design reference (dbt now builds it in `gold`) |
| `sql/02_dml_sample_data.sql` | Fictional Project 1 sample records for the DDL above |
| `sql/03_business_queries.sql` | Seven analytical queries, run against the `gold` schema |

## Proposed architecture

The architecture has three paths: CinePile text produces `MENTION` and `DESCRIBED` evidence, the USDA catalogue provides canonical foods and aliases, and clip frames produce `VISUAL` evidence. The paths converge during normalization before loading the analytical model.

![Architecture](docs/architecture.png)

- **Bronze** — data exactly as downloaded (CinePile Parquet, SR Legacy CSV, frames), never modified.
- **Silver** — cleaned and processed: one row per clip, food found in text (`MENTION`, `DESCRIBED`) and in frames (`VISUAL`), normalised to canonical foods, with quality checks.
- **Gold** — star schema in PostgreSQL, built and tested with dbt, read by PowerBI.

In the proposed platform, a weekly **Airflow** DAG runs every step in order, services run in **Docker Compose**, and the detector is fine-tuned on a **Google Colab** GPU. The root Compose configuration provides the warehouse database, Python development tools, and local Airflow with its own metadata database. Model training runs independently using `vision/compose.yaml`.

In the current implementation the three layers are PostgreSQL schemas: `bronze` (loaded by Python), `silver` and `gold` (built by dbt). Visual frame files and detection JSON also remain on local disk.

## Data engineering scope

The pipeline ingests CinePile and USDA data, keeps the raw source records in `bronze`, cleans and validates them in `silver`, extracts food references from text, and aggregates them to the scene/food/evidence/method grain in the `gold` star schema. Rows that fail a rule are kept with a reason instead of being dropped.

Local visual inference produces file-based detections and loads them into the warehouse when a batch manifest is supplied. The [vision handoff](vision/README.md#handoff-to-the-data-engineering-pipeline) describes how frame detections become scene-level facts.

## Data model

![Star schema](docs/star_schema.png)

The star schema uses `fact_food_reference` as its central table and contains five dimensions:

- `dim_movie`
- `dim_scene`
- `dim_food`
- `dim_food_category`
- `dim_detection_method`

**Grain of `fact_food_reference`:** Each fact row represents one food in one scene, for one evidence type and one detection-method version. Text evidence knows the exact food (`food_key`); the detector only knows the category, so visual rows have `food_key` NULL. Every row has a `food_category_key`. The supported evidence types are:

- `MENTION` — found in subtitles
- `DESCRIBED` — found in the scene description
- `VISUAL` — detected in video frames

Repeated references at the same grain are stored in `occurrence_count`. Detection methods are versioned so that results remain reproducible when a text matcher or visual model changes.

## Requirements

New to the project? Follow the [getting started notebook](getting_started.ipynb) to set up the local stack and run your first Airflow DAG.

- Docker Engine or Docker Desktop with Docker Compose v2 for the container setup below. Python, PostgreSQL, and Python libraries are installed inside containers; no host installations are required.
- Alternatively, PostgreSQL and the `psql` command-line client for the manual setup.

### Python dependencies and exact versions

The Dockerfile uses the [official Python image](https://hub.docker.com/_/python), with Python **3.12.16** on Debian Bookworm. The development image installs the pipeline libraries, FFmpeg, and Deno for video processing and YouTube JavaScript challenges. Airflow uses its own official image and installs the same pipeline tools in a separate virtual environment.

Data engineering dependencies are listed directly in `requirements.txt` with exact versions. Docker installs them with pip, which resolves their indirect dependencies automatically; this is not a complete lockfile. Training dependencies are maintained separately in [`vision/requirements.txt`](vision/requirements.txt).

| Package | Use in the planned pipeline |
|---|---|
| [`huggingface-hub`](https://huggingface.co/docs/huggingface_hub/guides/download) | Download CinePile source files from Hugging Face |
| `pandas` | Clean and transform tabular data and read USDA CSV files |
| `pyarrow` | Read CinePile Parquet files, including through pandas |
| `psycopg[binary]` | Query PostgreSQL and load rows from Python |
| [`python-dotenv`](https://pypi.org/project/python-dotenv/) | Read local connection settings from `.env` |
| `spacy` | Installed for tokenization; the current text matcher (`dict-v1`) uses a plain regex alias dictionary in dbt (`stg_text_refs`) instead |
| `yt-dlp[default]` | Download source videos, with the YouTube challenge solver included |
| `dbt-core` / `dbt-postgres` | Build and test the silver and gold layers |


Airflow **3.3.2** is installed through `apache/airflow:3.3.2-python3.12`, not through the root requirements. Its pipeline tasks use an isolated virtual environment so the pipeline libraries do not change Airflow's own dependencies. Label Studio is not installed; annotation setup belongs to the independent vision project.

## Running with Docker

Run these commands from the repository root:

```bash
cp .env.example .env
# Edit .env to choose your local database password.
docker compose up -d --build --wait
```

If `.env` already exists, edit it instead of copying over it. On Linux/WSL, set `LOCAL_UID` and `LOCAL_GID` in `.env` to the output of `id -u` and `id -g` if they differ from 1000. This makes files created in the mounted project folder belong to your local user.

Compose starts four services: `python`, warehouse `postgres`, `airflow`, and metadata `airflow-postgres`. Airflow runs in [standalone development mode](https://airflow.apache.org/docs/apache-airflow/3.3.2/start.html), starting its scheduler, DAG processor, API server, and triggerer in one container. The Python service waits for the warehouse; Airflow waits for both databases. `--wait` waits for the configured health checks. Allow extra time and memory for the first Airflow startup.

The setup is for local development. Airflow is exposed only on localhost at `http://localhost:8080` (or `AIRFLOW_PORT` from `.env`). It automatically initializes its metadata database. See [Airflow setup and login](airflow/README.md) for the generated admin password and workflow commands.

The warehouse starts empty. The [weekly pipeline](#weekly-pipeline) creates the `bronze` schema, and dbt builds `silver` and `gold`.

### Work in the Python container

Open Python, open a shell, or check the installed dependencies:

```bash
docker compose exec python python
docker compose exec python bash
docker compose exec python python -m pip check
```

Exit Python or Bash before running the next command. The project is mounted at `/workspace`, so edits in your IDE are immediately available inside the container and files you create there appear in your project. The container stays running for interactive development; it does not automatically execute a pipeline.

Compose sets the standard PostgreSQL connection variables (`PGHOST=postgres`, `PGPORT=5432`, `PGDATABASE`, `PGUSER`, and `PGPASSWORD`) in the Python service. To check the connection and the gold table counts without installing a host client:

```bash
docker compose exec python python scripts/check_warehouse.py
```

The `gold` tables exist only after the first pipeline run. Inside Docker, use the service name `postgres` and port `5432`; the host port setting in `.env` is for clients outside Docker.

The [vision project](vision/README.md) has its own Compose stack for annotation and training. The root Airflow image includes a separate CPU inference environment.

### Weekly pipeline

The `weekly_pipeline` DAG (`airflow/dags/weekly_pipeline.py`) takes CinePile and USDA SR Legacy through the three layers:

```text
ingest_cinepile ─► ingest_visual ─┐
ingest_usda ─────────────────────┴─► dbt_silver ─► dbt_gold
```

- **Bronze (Python):** `pipeline.ingest_cinepile` and `pipeline.ingest_usda` load source rows; `pipeline.ingest_visual` processes a batch manifest if present and stores model output in `bronze.visual_batches`. `bronze.ingestion_log` records source files. `pipeline/bronze.sql` creates the schema with `CREATE … IF NOT EXISTS` and never drops anything.
- **Silver (dbt):** `dbt_silver` loads the seeds and builds the cleaned clip, food, text, and visual models. Clips that fail a rule keep a `reject_reason` and are listed in `silver.rejected_clips`.
- **Gold (dbt):** `dbt_gold` builds the dimensions, `gold.fact_food_reference` and the serving view `gold.current_food_references`. Each build replaces the fact table with text and visual references for the selected mode.

Each dbt task runs `dbt build`, so the models and their tests (`unique`, `not_null`, `relationships`, `accepted_values` and the custom tests in `dbt/tests/`) run together; a failing test stops the DAG. Every cleaning and validation rule is listed in [docs/data_quality_rules.md](docs/data_quality_rules.md).

The DAG has a `mode` parameter:

- **`sample`** (default) reads the versioned offline sample in [`sample_data/`](sample_data/README.md): 54 clips and 46 foods, with no network access.
- **`full`** downloads CinePile from Hugging Face at a pinned revision and the official SR Legacy zip, and checks the zip's sha256. CinePile is gated, so set `HF_TOKEN` in `.env` first.

The batch id is `<mode>_<logical date>`, for example `sample_2026-11-24`. For visual processing, supply `data/bronze/frame_manifests/<batch_id>.json` before the run, using [the example manifest](examples/visual_frames.json). Each clip link must already be in the selected mode's CinePile bronze data. If the manifest is absent, the visual task skips inference and the text pipeline continues. A present but invalid manifest, missing checkpoint, or failed inference fails the task. Frame extraction and manifest generation are not automatic.

The Airflow image uses CPU inference and defaults to confidence `0.40`; set `VISUAL_CONFIDENCE=0.35` in `.env` and recreate Airflow to change it. A repeated batch replaces its database output after successful processing; its individual JSON files remain on disk. For each clip and model version, dbt uses the latest processed batch, so each manifest should include the complete set of frames to use for that clip.

CinePile is almost static, so each weekly run ingests only the **next `clips_per_run` clips** not loaded yet. The default is 200, about what the visual step can download in a week; `0` means all remaining. The clips are taken in a fixed, shuffled order (sorted by the md5 hash of their link), so each week gets clips from many movies and the same history always gives the same next clips. The weekly batches accumulate in the warehouse. In `full` mode the run also warns when Hugging Face publishes a new CinePile revision. See [rules I1–I4](docs/data_quality_rules.md#i-weekly-increment-pipelineingest_cinepilepy).

The same steps can be run by hand from the Python container, in this order:

```bash
docker compose exec python python -m pipeline.ingest_cinepile --mode sample --batch sample_test
docker compose exec python python -m pipeline.ingest_usda --mode sample --batch sample_test
docker compose exec python dbt build --project-dir dbt --profiles-dir dbt --vars '{"mode": "sample"}'
```

The batch id must start with `<mode>_`, because dbt selects the bronze rows by that prefix.

The canonical foods, aliases and exclusion phrases live in `dbt/seeds/`. Changing them changes the text matcher, so register a new version of `subtitle_match` and `description_match` in `dbt/seeds/detection_methods.csv`. A normal `dbt build` rebuilds the facts for all batches with the current method version; historical text facts are not retained in gold, even though the method seed can retain older versions.

Gold represents one mode at a time. Changing mode rebuilds silver and gold for the selected mode; USDA bronze tables are also replaced on each ingestion. Run both ingestions in the desired mode before building, or use separate databases to keep sample and full results side by side. Visual results flow from bronze through dbt so gold rebuilds preserve them.

#### Integration regression test

The integration test uses the offline sample and a **new, empty** database whose name starts with `tasty_ingestion_test_`. It runs ingestions and dbt builds, modifies test data to simulate corrections and empty batches, and verifies a synthetic sample-to-full mode change and the genre report. It refuses to run without the explicit opt-in or if the database already has pipeline schemas. It does not download the full dataset.

```bash
docker compose exec postgres sh -c 'createdb -U "$POSTGRES_USER" tasty_ingestion_test_run1'
docker compose exec -e PGDATABASE=tasty_ingestion_test_run1 -e TASTY_TEST_ALLOW_MUTATIONS=1 python python -m unittest discover -s tests -p 'test_warehouse_pipeline.py' -v
```

The test leaves its data in that database for inspection. To repeat it, create another empty database with the same prefix and update both commands.

### Download videos and extract frames

The development container includes [yt-dlp](https://github.com/yt-dlp/yt-dlp#installation), its JavaScript challenge solver, Deno, FFmpeg, and FFprobe. `yt_clip_link` is source metadata rather than a Python package. To download an individual source video, replace the URL placeholder:

```bash
docker compose exec python yt-dlp --no-playlist --write-info-json -o 'data/bronze/videos/%(id)s.%(ext)s' 'YOUTUBE_URL'
```

Preserve the CinePile clip boundaries and original metadata when processing a downloaded video; a parent video URL alone does not identify the clip's start/end timestamps. Batch ingestion, retries, and source-to-clip manifests are still to be implemented. FFmpeg can extract frames from a local clip after creating its output directory:

```bash
docker compose exec python mkdir -p frames/clip_001
docker compose exec python ffmpeg -i data/bronze/videos/clip_001.mp4 -vf fps=1 frames/clip_001/frame_%06d.jpg
```

Replace the example input filename with your actual local clip. These commands run only when you invoke them; Docker startup does not download videos.

### dbt

The tracked dbt profile reads the same `PG*` environment variables as Python. The macro `dbt/macros/generate_schema_name.sql` writes the models to plain `silver` and `gold` schemas instead of dbt's default `<target>_<schema>` names. To check the connection or build only one layer:

```bash
docker compose exec python dbt debug --project-dir dbt --profiles-dir dbt
docker compose exec python dbt build --project-dir dbt --profiles-dir dbt --select path:models/gold
```

The `mode` variable (`sample` by default) chooses which bronze batches dbt reads.

### Process local frames into visual silver data

The supplied checkpoint is stored at `vision/models/weights.pt` and is ignored by Git. It was trained with RF-DETR Small at 512 × 512 pixels with stretch resizing. Its eleven classes use IDs 0–10 and are recorded in `vision/configs/food_class_order.json`. The earlier YOLO training configuration is a separate template.

1. Place frames in `data/bronze/images/`. Copy `examples/visual_frames.json` to `data/bronze/visual_frames.json` and list each frame with its project-relative image path, clip link, and timestamp in seconds. No source images are included in the repository.
2. Build the CPU inference image once. This downloads its dependencies; inference itself runs without network access:

   ```bash
   docker compose --profile visual build visual-inference
   ```

3. Run inference and silver processing:

   ```bash
   docker compose run --rm visual-inference python -m pipeline.visual_silver \
     --manifest data/bronze/visual_frames.json \
     --batch visual_001
   ```

   The default confidence threshold is `0.40`; use `--confidence 0.35` to try the lower end of the requested range. Evaluate the threshold on labeled validation frames.

The command writes unmodified numeric detections and frame metadata to `data/bronze/detections/visual_001.json`, then validates boxes and maps class IDs to the configured food categories in `data/silver/visual_detections/visual_001.json`. Silver groups frames by clip and keeps negative frames, pixel bounding boxes, confidences, image checksums, and model provenance. Broad classes such as `fruit` remain categories; they are not guessed as a specific canonical food. A batch ID cannot overwrite an existing output. If a class is unmapped or a detection fails validation, raw output remains available and silver is not written; correct the mapping or input and use a new batch ID.

The standalone command only writes files. The weekly DAG invokes the same inference code and additionally loads its output into PostgreSQL. dbt groups category detections into presence episodes: multiple boxes in one frame count once, consecutive positive timestamps within three seconds form one episode, and a larger gap starts another. The rule is versioned as `presence3s-v1` in the detection method. This is a sampling heuristic, not object tracking. Visual facts link to `dim_food_category` and have no `food_key`; text facts can also link to a specific USDA food in `dim_food`. Q3 matches text and visual evidence by category.

### Update dependencies

Edit the versions directly in `requirements.txt`, then rebuild:

```bash
docker compose up -d --build --wait
```

The Dockerfile runs `pip check` during each image build. Vision dependencies are updated separately using the instructions in `vision/README.md`.

### Query the database

Open an interactive SQL session:

```bash
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

For pgAdmin or another host client, connect to `127.0.0.1`, port `5432`, database `tasty_screen`, and user `tasty_screen`, using the password in `.env`. If you change the port, database, or user in `.env`, use those values instead. Containers on the Compose network connect to `postgres:5432`.

The port is bound to localhost. The example credentials are for local development, and `.env` is ignored by Git. If port 5432 is occupied, set `POSTGRES_PORT=5433` in `.env` before starting.

### Status, logs, and stopping

```bash
docker compose ps
docker compose logs -f postgres
docker compose down
```

The independent vision stack is stopped separately by running `docker compose down` from `vision/`.

`docker compose down` keeps the warehouse `postgres_data` volume, Airflow metadata `airflow_postgres_data`, and Airflow logs/configuration/login state in `airflow_home`. Starting the service again reuses the data. Changing the credentials in `.env` does not update an existing database.

### Resetting the database

The following commands **delete the warehouse data, Airflow metadata/history, and Airflow logs/configuration/login state**. They then start both databases empty; run the `weekly_pipeline` DAG again to refill the warehouse:

```bash
docker compose down --volumes
docker compose up -d --build --wait
```

On WSL 2, if `docker --version` reports that Docker is unavailable, start Docker Desktop and enable **Settings → Resources → WSL Integration** for your distribution. Confirm that both `docker --version` and `docker compose version` work before running the commands above.

## Running the SQL

`sql/03_business_queries.sql` starts with `SET search_path TO gold`, so it reads the star schema built by dbt. After a pipeline run:

```bash
docker compose exec postgres sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /sql/03_business_queries.sql'
```

For pgAdmin or another client, connect as described in [Query the database](#query-the-database), open **Tools → Query Tool** and run the same file.

`sql/01_ddl_star_schema.sql` and `sql/02_dml_sample_data.sql` are the Project 1 design of the star schema and its fictional example rows. They are kept as reference; the pipeline does not use them.

## Business Questions

The queries examine:

1. Food categories most often shown on screen
2. Foods most often mentioned in dialogue
3. Foods both mentioned and shown in the same scene
4. Food-reference rates by movie genre
5. Food categories appearing across the widest range of genres
6. Movies containing the most food references
7. Visual appearances of beverages compared with solid food

Q1, Q3 and Q7 need `VISUAL` evidence, so they return no rows until the detector output is loaded.

## Project status

- **Done:** the weekly Airflow DAG with text and optional manifest-driven visual evidence, the versioned offline sample, and the analytical SQL queries.
- **Planned:** automatic frame extraction and manifest creation, the reporting notebook and the Power BI dashboards.

No results on real data are recorded yet. The next step is a full `sample` run of the `weekly_pipeline` DAG, saving its log and the output of the queries as evidence.

## Data sources

The proposed full platform uses:

- [CinePile](https://huggingface.co/datasets/tomg-group-umd/cinepile) for movie, clip, subtitle, and scene-description data
- [USDA FoodData Central — SR Legacy](https://fdc.nal.usda.gov/download-datasets) as the canonical food catalogue
- A group-created frame-annotation set for the proposed visual food detector

Source datasets and movie frames are not included in this repository.

## Team

| Member | Contribution |
|---|---|
| Xchel RICO VILLA | 33% |
| Bao Huy TRAN | 33% |
| Mohamad CHEHAB | 33% |
