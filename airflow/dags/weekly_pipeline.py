"""Weekly pipeline DAG for Tasty Screen.

The two sources are loaded into bronze with Python (ingestion), then dbt cleans them
into silver and builds the star schema in gold.

Params:
  mode: "sample" uses the files in sample_data/, "full" downloads CinePile and USDA
        (needs HF_TOKEN).
  clips_per_run: how many new CinePile clips to load each week. 0 loads all of them.

Each run writes its rows with batch_id = <mode>_<date>, for example sample_2026-11-24.
"""

from datetime import datetime, timezone
import json
import os
import subprocess

from airflow.sdk import Param, dag, get_current_context, task


def run_settings():
    context = get_current_context()
    mode = context["params"]["mode"]
    # manual runs don't always have a logical date in Airflow 3, use the run date then
    day = context.get("ds") or context["dag_run"].run_after.strftime("%Y-%m-%d")
    return context, mode, f"{mode}_{day}"


def ingest_step(step):
    """Runs python -m pipeline.<step> to load one source into bronze."""

    @task(task_id=step)
    def run():
        context, mode, batch = run_settings()
        command = [os.environ["PIPELINE_PYTHON"], "-m", f"pipeline.{step}", "--mode", mode, "--batch", batch]
        if step == "ingest_cinepile":
            command += ["--clips-per-run", str(context["params"]["clips_per_run"])]
        subprocess.run(command, cwd="/workspace", check=True)

    return run()


def dbt_step(task_id, selection):
    """Runs dbt build (models and their tests) on part of the project."""

    @task(task_id=task_id)
    def run():
        _, mode, _ = run_settings()
        subprocess.run(
            ["/opt/pipeline/venv/bin/dbt", "build", "--select", *selection,
             # tests that read silver and gold only run in the gold step
             "--indirect-selection", "buildable",
             "--vars", json.dumps({"mode": mode}),
             "--project-dir", "/workspace/dbt", "--profiles-dir", "/workspace/dbt"],
            check=True,
        )

    return run()


@dag(
    dag_id="weekly_pipeline",
    schedule="@weekly",  # every week once unpaused; it can also be triggered by hand
    start_date=datetime(2026, 11, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    is_paused_upon_creation=True,
    params={
        "mode": Param("sample", enum=["sample", "full"], description="sample or full"),
        "clips_per_run": Param(200, type="integer", minimum=0,
                               description="new clips per run, 0 = all"),
    },
    tags=["tasty-screen"],
)
def weekly_pipeline():
    bronze = [ingest_step("ingest_cinepile"), ingest_step("ingest_usda")]
    frames = ingest_step("prepare_visual_frames")
    visual = ingest_step("ingest_visual")
    silver = dbt_step("dbt_silver", ["resource_type:seed", "path:models/silver"])
    gold = dbt_step("dbt_gold", ["path:models/gold"])
    publish = ingest_step("publish_site")  # website files, from gold.web_category_frames
    bronze[0] >> frames >> visual
    [bronze[1], visual] >> silver >> gold >> publish


weekly_pipeline()
