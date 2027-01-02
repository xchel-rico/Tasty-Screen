-- Bronze layer: source data exactly as received (no cleaning, no typing beyond
-- what the file format gives). Created by the pipeline with IF NOT EXISTS, never DROP.
-- Silver and gold are built from these tables by dbt (dbt/models/).
SELECT pg_advisory_xact_lock(7101);  -- two parallel tasks must not create a table at once
CREATE SCHEMA IF NOT EXISTS bronze;

-- Imported Roboflow images and their human annotations; distinct from model output.
CREATE TABLE IF NOT EXISTS bronze.annotated_images (
    image_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    split TEXT NOT NULL,
    filename TEXT NOT NULL,
    image_sha256 TEXT NOT NULL,
    image_bytes BYTEA NOT NULL,
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    annotations JSONB NOT NULL,
    UNIQUE (dataset_id, split, filename)
);

-- Each processed manifest is replaced atomically on retry. The full frame-level
-- output (including empty frames and provenance) is retained for reprocessing.
CREATE TABLE IF NOT EXISTS bronze.visual_batches (
    batch_id VARCHAR(40) PRIMARY KEY,
    raw_output JSONB NOT NULL,
    silver_output JSONB NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- One row per CinePile question (the source grain: ~32 rows per clip).
-- Loaded incrementally: each batch adds the rows of the clips it selected.
CREATE TABLE IF NOT EXISTS bronze.cinepile_rows (
    batch_id             VARCHAR(40) NOT NULL,
    source_file          TEXT        NOT NULL,
    source_row           INT         NOT NULL,   -- row number inside source_file
    movie_name           TEXT,
    year                 BIGINT,
    genre                TEXT[],
    yt_clip_title        TEXT,
    yt_clip_link         TEXT,
    movie_scene          TEXT,
    subtitles            TEXT,
    question             TEXT,
    choices              TEXT[],
    answer_key           TEXT,
    answer_key_position  BIGINT,
    question_category    TEXT,
    hard_split           TEXT,
    visual_reliance      TEXT,
    video_id             TEXT,                   -- source column videoID
    PRIMARY KEY (batch_id, source_file, source_row)
);

-- USDA SR Legacy reference files, all columns kept as text. Static catalogue:
-- every run replaces the whole table.
CREATE TABLE IF NOT EXISTS bronze.usda_food (
    batch_id VARCHAR(40) NOT NULL, fdc_id TEXT, data_type TEXT, description TEXT,
    food_category_id TEXT, publication_date TEXT
);
CREATE TABLE IF NOT EXISTS bronze.usda_food_nutrient (
    batch_id VARCHAR(40) NOT NULL, id TEXT, fdc_id TEXT, nutrient_id TEXT, amount TEXT,
    data_points TEXT, derivation_id TEXT, min TEXT, max TEXT, median TEXT, footnote TEXT,
    min_year_acquired TEXT
);
CREATE TABLE IF NOT EXISTS bronze.usda_nutrient (
    batch_id VARCHAR(40) NOT NULL, id TEXT, name TEXT, unit_name TEXT, nutrient_nbr TEXT, rank TEXT
);

-- What each run ingested: file, rows, checksum. Lineage for bronze.
CREATE TABLE IF NOT EXISTS bronze.ingestion_log (
    batch_id     VARCHAR(40) NOT NULL,
    source       VARCHAR(30) NOT NULL,
    mode         VARCHAR(10) NOT NULL,
    origin       TEXT        NOT NULL,
    file_name    TEXT        NOT NULL,
    file_sha256  CHAR(64)    NOT NULL,
    rows_loaded  INT         NOT NULL,
    ingested_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (batch_id, source, file_name)
);
