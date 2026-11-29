"""PostgreSQL integration test for the ingestion branch's text warehouse.

Run only in a new disposable database; see README's validation instructions.
"""
import os
from pathlib import Path
import subprocess
import sys
import unittest

import psycopg

ROOT = Path(__file__).resolve().parents[1]
FIRST = "sample_2026-11-01"
SECOND = "sample_2026-11-08"
FULL = "full_2026-12-01"


def command(*args):
    completed = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
    if completed.returncode:
        raise AssertionError(f"Command failed: {' '.join(args)}\n{completed.stdout}\n{completed.stderr}")


def query(sql, params=()):
    with psycopg.connect() as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall() if cur.description else []


def build(mode="sample"):
    command("dbt", "build", "--project-dir", "dbt", "--profiles-dir", "dbt",
            "--vars", '{"mode": "' + mode + '"}')


def rebuild_facts():
    command("dbt", "run", "--project-dir", "dbt", "--profiles-dir", "dbt",
            "--select", "fact_food_reference", "--vars", '{"mode": "sample"}')


def ingest(batch):
    command(sys.executable, "-m", "pipeline.ingest_cinepile", "--mode", "sample",
            "--batch", batch, "--clips-per-run", "20")


def facts():
    return query("SELECT * FROM gold.fact_food_reference ORDER BY food_reference_key")


class WarehousePipelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ.get("TASTY_TEST_ALLOW_MUTATIONS") != "1" or not os.environ.get("PGDATABASE", "").startswith("tasty_ingestion_test_"):
            raise unittest.SkipTest("requires opt-in and an empty disposable tasty_ingestion_test_* database")
        occupied = query("SELECT nspname FROM pg_namespace WHERE nspname IN ('bronze','silver','gold')")
        if occupied:
            raise RuntimeError(f"test database must be empty; found existing schemas: {occupied}")

    def test_batches_corrections_empty_mode_changes_and_null_genre(self):
        command(sys.executable, "-m", "pipeline.ingest_usda", "--mode", "sample", "--batch", FIRST)
        ingest(FIRST)
        build()
        original = facts()
        self.assertTrue(original)
        self.assertEqual(query("SELECT count(DISTINCT yt_clip_link) FROM bronze.cinepile_rows WHERE batch_id=%s", (FIRST,))[0][0], 20)

        ingest(FIRST)
        build()
        self.assertEqual(original, facts(), "rerunning a batch must be idempotent")

        ingest(SECOND)
        build()
        batches = query("SELECT batch_id, count(DISTINCT yt_clip_link) FROM bronze.cinepile_rows GROUP BY batch_id ORDER BY batch_id")
        self.assertEqual(batches, [(FIRST, 20), (SECOND, 20)])
        self.assertEqual(query("SELECT count(*) FROM (SELECT yt_clip_link FROM bronze.cinepile_rows GROUP BY yt_clip_link HAVING count(DISTINCT batch_id)>1) AS overlap")[0][0], 0)
        self.assertGreater(query("SELECT count(*) FROM gold.fact_food_reference WHERE batch_id=%s", (SECOND,))[0][0], 0)

        # Simulate a correction to an old batch after a later one has been loaded.
        changed = query("UPDATE silver.stg_text_refs SET occurrence_count=occurrence_count+9 WHERE ctid=(SELECT ctid FROM silver.stg_text_refs WHERE batch_id=%s ORDER BY clip_link,canonical_food_name,reference_type LIMIT 1) RETURNING clip_link,canonical_food_name,reference_type,occurrence_count", (FIRST,))[0]
        consistency = subprocess.run(
            ["dbt", "test", "--project-dir", "dbt", "--profiles-dir", "dbt",
             "--select", "assert_text_facts_match_silver", "--vars", '{"mode": "sample"}'],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertNotEqual(consistency.returncode, 0, "the consistency check must detect stale facts")
        self.assertIn("assert_text_facts_match_silver", consistency.stdout)
        rebuild_facts()
        count = query("SELECT r.occurrence_count FROM gold.fact_food_reference r JOIN gold.dim_scene s ON r.scene_key=s.scene_key JOIN gold.dim_food f ON r.food_key=f.food_key WHERE s.clip_link=%s AND f.canonical_food_name=%s AND r.reference_type=%s", changed[:3])
        self.assertEqual(count, [(changed[3],)], "a later batch must not block older corrections")

        # Simulate a reprocessed batch with no references and check the other survives.
        before_first = query("SELECT count(*) FROM gold.fact_food_reference WHERE batch_id=%s", (FIRST,))[0][0]
        query("DELETE FROM silver.stg_text_refs WHERE batch_id=%s", (SECOND,))
        rebuild_facts()
        self.assertEqual(query("SELECT count(*) FROM gold.fact_food_reference WHERE batch_id=%s", (SECOND,))[0][0], 0)
        self.assertEqual(query("SELECT count(*) FROM gold.fact_food_reference WHERE batch_id=%s", (FIRST,))[0][0], before_first)

        # Run the actual Q4 query with a known fact in the NULL-genre group.
        query_text = (ROOT / "sql/03_business_queries.sql").read_text()
        q4 = query_text.split("-- Q4.", 1)[1].split("-- Q5.", 1)[0].split("\n", 1)[1]
        with psycopg.connect() as conn, conn.cursor() as cur:
            cur.execute("SET LOCAL search_path TO gold")
            cur.execute("UPDATE dim_movie SET genre=NULL WHERE movie_key=(SELECT movie_key FROM fact_food_reference LIMIT 1)")
            cur.execute("SELECT count(*) FROM fact_food_reference r JOIN dim_movie m ON m.movie_key=r.movie_key JOIN dim_detection_method d ON d.method_key=r.method_key WHERE m.genre IS NULL AND d.is_current")
            unknown_facts = cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM dim_scene s JOIN dim_movie m ON m.movie_key=s.movie_key WHERE m.genre IS NULL")
            unknown_scenes = cur.fetchone()[0]
            cur.execute("SELECT round(100.0 * %s / %s, 1)", (unknown_facts, unknown_scenes))
            expected_rate = cur.fetchone()[0]
            cur.execute(q4)
            rates = dict(cur.fetchall())
            self.assertGreater(unknown_facts, 0)
            self.assertEqual(rates[None], expected_rate, "Q4 must include facts whose genre is NULL")
            conn.rollback()

        # Use sample source rows as synthetic full-mode bronze input; no network access.
        columns = query("SELECT column_name FROM information_schema.columns WHERE table_schema='bronze' AND table_name='cinepile_rows' ORDER BY ordinal_position")
        names = [row[0] for row in columns if row[0] != "batch_id"]
        fields = ", ".join('"' + name.replace('"', '""') + '"' for name in names)
        query(f"INSERT INTO bronze.cinepile_rows (batch_id, {fields}) SELECT %s, {fields} FROM bronze.cinepile_rows WHERE batch_id=%s", (FULL, FIRST))
        build("full")
        self.assertEqual(query("SELECT DISTINCT batch_id FROM gold.fact_food_reference"), [(FULL,)])
        self.assertGreater(len(facts()), 0)

        build("sample")
        self.assertEqual(query("SELECT DISTINCT batch_id FROM gold.fact_food_reference ORDER BY batch_id"), [(FIRST,), (SECOND,)])
        self.assertEqual(len(facts()), len({row[0] for row in facts()}))


if __name__ == "__main__":
    unittest.main()
