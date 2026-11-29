"""Shared helpers: command-line arguments, checksums and database access."""
import argparse
import hashlib
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = ROOT / "sample_data"
BRONZE_SQL = ROOT / "pipeline" / "bronze.sql"


def parse_args(description):
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--mode", choices=["sample", "full"], default="sample")
    p.add_argument("--batch", required=True, help="batch_id, at most 40 characters")
    p.add_argument("--clips-per-run", type=int, default=0,
                   help="ingest_cinepile only: new clips taken per run, 0 = all remaining")
    args = p.parse_args()
    if len(args.batch) > 40:
        p.error("--batch must be at most 40 characters (fact_food_reference.batch_id)")
    if not args.batch.startswith(args.mode + "_"):
        p.error("--batch must start with '<mode>_' (e.g. sample_2026-11-24): dbt filters on it")
    return args


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def connect():
    """Uses the standard PG* environment variables. Creates the bronze schema if missing."""
    conn = psycopg.connect()
    conn.execute(BRONZE_SQL.read_text())  # CREATE ... IF NOT EXISTS, never DROP
    conn.commit()
    return conn


def log_file(cur, batch, source, mode, origin, path, rows):
    cur.execute(
        """INSERT INTO bronze.ingestion_log
               (batch_id, source, mode, origin, file_name, file_sha256, rows_loaded)
           VALUES (%s, %s, %s, %s, %s, %s, %s)
           ON CONFLICT (batch_id, source, file_name) DO UPDATE
           SET file_sha256 = EXCLUDED.file_sha256, rows_loaded = EXCLUDED.rows_loaded,
               origin = EXCLUDED.origin, ingested_at = now()""",
        (batch, source, mode, origin, Path(path).name, sha256(path), rows),
    )
    print(f"  {Path(path).name}: {rows:,} rows loaded, sha256 {sha256(path)[:12]}…")
