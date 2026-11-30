# Food detector

This folder holds the visual-model work: choosing and downloading frames, annotation, the detector versions and what is handed to the data engineering pipeline. It runs on its own, without PostgreSQL or the containers of the [main project](../README.md). The main project owns ingestion, cleaning, the warehouse and the analytical results.

There are two detector versions:

| Version | Model | Classes | Where it runs |
|---|---|---|---|
| v0 | YOLO11n pre-trained on COCO, no fine-tuning | 14 COCO food, drink and tableware classes | Locally, on the laptop GPU |
| v1 | RF-DETR medium, fine-tuned on our annotated frames | 11 project classes | Roboflow |

The supplied local checkpoint was identified as RF-DETR Small, so it is documented separately from the RF-DETR Medium Roboflow run below. Its results have not been evaluated here.

## Contents

```text
vision/
├── README.md
├── compose.yaml, Dockerfile, .env.example, requirements.txt   # CPU Docker environment
├── configs/
│   ├── dataset.yaml   # the 13 starting classes, used for the pre-labels
│   └── train.yaml     # local YOLO training template (not used for v1)
└── scripts/
    ├── make_selected_clips.py   # 1. choose the CinePile clips
    ├── download_frames.py       # 2. download them and extract one frame every 2 s
    ├── score_frames.py          # 3. score every frame with v0
    ├── select_frames.py         # 4. choose the 1,550 frames to annotate
    └── make_prelabels.py        # 5. v0 boxes as pre-labels for Roboflow
```

Frames, videos, model weights and Roboflow exports with images stay out of Git (`data/`, `models/`, `runs/` and `.venv/` are ignored). The frames come from copyrighted films.

## From clips to annotated frames

The whole process, with the results measured at each step, is in [docs/frame_dataset.md](../docs/frame_dataset.md). In short:

1. `make_selected_clips.py` picks 955 CinePile clips: 805 with a food word in the visual descriptions and 150 random control clips.
2. `download_frames.py` downloaded 764 of them: 59,720 frames, 1.8 GB.
3. `score_frames.py` scores every frame with v0 (about 15 minutes on an RTX 4060 laptop GPU).
4. `select_frames.py` chooses 1,550 frames (70% likely food, 15% uncertain, 15% without food), split 70/15/15 by clip, in `shared_50` and 15 batches of 100.
5. `make_prelabels.py` writes the v0 boxes as YOLO pre-labels so annotators only correct them.
6. The frames were annotated in a private Roboflow project with 11 classes: pizza, burger-sandwich, hot dog, salad-vegetables, fruit, cake-dessert, other food, soup, hot drink, alcoholic drink, soft drink-bottle. They are the same categories the pipeline uses in `dbt/seeds/food_dictionary.csv`.

## Environments

Steps 1 and 2 need Python 3, `datasets`, `pandas`, `yt-dlp`, `ffmpeg` and a Hugging Face login (CinePile is gated). Steps 3 to 5 need the YOLO model and run fastest on a GPU.

### Local GPU environment (used for steps 3 to 5)

`vision/.venv` has PyTorch 2.14.1 + CUDA 13.0 and `ultralytics` 8.3.253. It is not built from `requirements.txt`, which pins CPU wheels that do not exist for CUDA. Close Docker Desktop while it runs: on a 14 GB laptop, Docker Desktop, a browser and the GPU together used up the RAM.

### Docker CPU environment

From the repository root:

```bash
cd vision
cp .env.example .env
# On Linux/WSL, set LOCAL_UID and LOCAL_GID to your `id -u` and `id -g` values.
docker compose up -d --build --wait
docker compose exec vision python -m pip check
docker compose exec vision bash
```

If `.env` already exists, edit it instead of copying over it. The shell opens at `/workspace/vision`, and only this folder is mounted. The image installs `requirements.txt` (YOLO with CPU PyTorch) and does not read the root project settings. The Compose project is named `tasty-screen-vision`, so it can run at the same time as the data engineering stack.

```bash
docker compose up -d --build --wait   # rebuild after changing requirements.txt
docker compose ps
docker compose down
```

From the repository root you can also run `docker compose --env-file vision/.env -f vision/compose.yaml up -d --build --wait`.

## v1 in Roboflow

v1 is `food-annotations-1-rfdetr-medium-t1`, trained in Roboflow on the dataset version of 2026-11-29. Metrics on the test set:

| mAP@50 | Precision | Recall | F1 |
|---|---|---|---|
| 24.0% | 31.1% | 32.7% | 24.9% |

What the confusion matrix shows:

- The classes with enough examples are recognized: pizza, cake-dessert, fruit, other food, hot drink and soft drink-bottle.
- The three drink classes are confused with each other. Alcoholic drink is the most missed class (18 objects). A glass or a bottle does not show what is inside, and annotators also hesitated there.
- Burger-sandwich, hot dog, salad-vegetables and soup have almost no examples in the test set, so their scores carry no information but still pull the mean down.
- The most frequent false positives are soft drink-bottle and hot drink boxes where nothing was annotated. Some of them may be real bottles or cups that were not labelled.

None of the business questions needs to tell alcohol from soft drinks: Q7 only uses `is_beverage`. The drink confusion is therefore a known limitation, not a blocker.

`configs/train.yaml` was the starting template for training YOLO locally. It was not used for v1.

## Handoff to the data engineering pipeline

The visual entry point (`pipeline/visual_silver.py`) reads the checkpoint at `vision/models/weights.pt` and bronze frames. It writes the raw numeric detections to bronze, then validates and maps them to food categories in file-based silver. Results retain clip, timestamp, confidence, pixel bounding boxes, image dimensions, checkpoint hash, processing settings, and batch ID. Frames with no detections remain present.

The weekly DAG runs inference when a batch manifest is available. dbt registers the model and threshold, groups detections using the three-second category-presence rule described in the [main README](../README.md#data-model), and loads category-level `VISUAL` facts. These episodes approximate presence; they do not track individual objects. Automatic frame extraction and manifest creation remain to be implemented; the [getting started notebook](../getting_started.ipynb) (section 7) shows the manual steps for the sample.

The detector gives a category, so queries that compare `MENTION` and `VISUAL` facts (Q3) must match them by `food_category`. Pipeline ingestion and warehouse loading belong in the main project.

### Run inference outside the DAG

The checkpoint is ignored by Git. It was trained with RF-DETR Small at 512 × 512 pixels with stretch resizing. Its eleven classes use IDs 0–10 and are recorded in `vision/configs/food_class_order.json`. To test it on frames without Airflow or PostgreSQL, from the repository root:

1. Place frames in `data/bronze/images/`. Copy `examples/visual_frames.json` to `data/bronze/visual_frames.json` and list each frame with its project-relative image path, clip link, and timestamp in seconds.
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

   The default confidence threshold is `0.40`; use `--confidence 0.35` to try a lower one. Evaluate the threshold on labeled validation frames.

The command writes unmodified numeric detections to `data/bronze/detections/visual_001.json`, then validates boxes and maps class IDs to food categories in `data/silver/visual_detections/visual_001.json`. Broad classes such as `fruit` remain categories; they are not guessed as a specific canonical food. A batch ID cannot overwrite an existing output. If a class is unmapped or a detection fails validation, raw output remains available and silver is not written; correct the mapping or input and use a new batch ID. This command only writes files; the weekly DAG runs the same code and also loads the output into PostgreSQL.
