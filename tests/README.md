# Tests

The checks that run in every pipeline run are the dbt tests (see the main README). The Python tests in this folder are extra checks we run by hand after changing the pipeline.

| File | What it checks | Needs a database |
|---|---|---|
| `test_prepare_visual_frames.py` | Frame extraction, manifest format, failures and retries with simulated downloads | No |
| `test_visual_silver.py` | The detector output is validated and mapped to food categories correctly (with a fake model) | No |
| `test_warehouse_pipeline.py` | Running the sample twice, corrections, empty batches and switching from sample to full | Yes |
| `test_visual_warehouse.py` | Detections end up in `frame`, `frame_detection` and the fact table as expected | Yes |

## Database tests

These tests change data, so they only run on a new, empty database whose name starts with `tasty_ingestion_test_`. They use the offline sample and download nothing.

```bash
docker compose exec postgres sh -c 'createdb -U "$POSTGRES_USER" tasty_ingestion_test_run1'
docker compose exec -e PGDATABASE=tasty_ingestion_test_run1 -e TASTY_TEST_ALLOW_MUTATIONS=1 python \
  python -m unittest discover -s tests -p 'test_warehouse_pipeline.py' -v
```

The data stays in that database so you can look at it. To run a test again, create a new database (`..._run2`) and change the name in both commands.
