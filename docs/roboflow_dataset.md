# Human-annotated Roboflow examples

Roboflow YOLOv8 ZIPs are imported independently of the model prediction
pipeline. `bronze.annotated_images` retains image bytes, their checksum, split,
dataset version and all annotations, including images without boxes.
`gold.dim_annotated_image` has one row per image and
`gold.fact_food_annotation` has one row per human-drawn box with a category key
and normalized YOLO centre coordinates. These facts are not included in the
prediction counts or research statistics.

From the project root, with the warehouse and existing categories available:

```bash
docker compose exec python python -m pipeline.ingest_roboflow 'Food annotations.v6i.yolov8.zip'
docker compose exec python dbt build --project-dir dbt --profiles-dir dbt --select dim_annotated_image fact_food_annotation assert_annotated_food_boxes
docker compose exec python python -m pipeline.publish_annotated_examples
```

The import extracts the export under `data/bronze/roboflow/<workspace>/<project>/<version>/`
and atomically replaces that dataset version in bronze. Rebuild the two gold
models after every import. The last command writes to `data/web/` for review;
the existing website publisher does not overwrite these dataset-example files.
For a configured R2 bucket, use a freshly created Compose container to load
the current `.env` and add `--bucket`:

```bash
docker compose run --rm --no-deps python python -m pipeline.publish_annotated_examples --bucket
```

The publisher uploads only images containing boxes, followed by one JSON file
per category under `dataset-examples/`. It checks image checksums, and existing
content-addressed images are reused. The website combines these examples with
model detections in each Movie scenes gallery. Labels are human annotations,
not model predictions or confidence scores. Ensure publication of the chosen
movie frames is authorized before publishing to a public bucket.
