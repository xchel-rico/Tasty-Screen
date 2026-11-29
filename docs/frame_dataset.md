# Frame dataset: from CinePile clips to a training set

This document explains how we build D3, the set of annotated frames used to fine-tune the food detector (v1). It covers every step from choosing the clips to the training set, with the results we measured at each step. Training itself, evaluation and the handoff to the pipeline are described in [vision/README.md](../vision/README.md).

```text
CinePile ─► 1. make_selected_clips.py ─► selected_clips.csv
YouTube  ─► 2. download_frames.py     ─► frames/<video_id>/<video_id>_<second>.jpg
            3. score_frames.py        ─► frame_scores.csv
            4. select_frames.py       ─► annotation_v3/ (shared_50 + batch_01..15) + manifest.csv
            5. make_prelabels.py      ─► annotation_v3_prelabels/
            6. Roboflow               ─► YOLO labels
            7. split by manifest.csv  ─► vision/data/food/ ─► train v1
```

| Step | Script | Status |
|---|---|---|
| 1. Select clips | `vision/scripts/make_selected_clips.py` | Done. |
| 2. Download frames | `vision/scripts/download_frames.py` | Done. |
| 3. Score frames | `vision/scripts/score_frames.py` | Done (2026-11-23). |
| 4. Select frames | `vision/scripts/select_frames.py` | Done. |
| 5. Pre-labels | `vision/scripts/make_prelabels.py` | Done. |
| 6. Annotation | Roboflow | Done, with 11 classes. |
| 7. Training v1 | Roboflow | Done. Integration with the pipeline pending. |

## Setup

Steps 1 and 2 run on Linux with Python 3, `yt-dlp`, `ffmpeg` and, preferably, Deno.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install datasets pandas huggingface_hub
pipx install yt-dlp          # keep it up to date: pipx upgrade yt-dlp
sudo apt install ffmpeg
hf auth login                # CinePile is gated: accept its conditions on Hugging Face first
```

CinePile is gated: each member accepts its conditions on Hugging Face and logs in with a read token. Tokens are never committed (Airflow reads `HF_TOKEN` from the environment).

Steps 3 to 5 use the `vision/.venv` environment, with PyTorch 2.14.1 + CUDA 13.0 and `ultralytics` 8.3.253.

## Step 1. Select the clips (`make_selected_clips.py`)

```bash
cd vision
python3 scripts/make_selected_clips.py --random 150
```

- CinePile has one row per question, about 32 per clip (303,829 rows, 9,396 clips). The script keeps one row per clip (`yt_clip_link`).
- It reads only the `<visual descriptions>` lines of `movie_scene`. The `<subtitle>` lines repeat the dialogue.
- A clip is a food clip when its visual descriptions contain a food word.
- It adds 150 random control clips with no food in the descriptions. We need them for two things:
  1. Negatives for training, so the detector also learns what is not food.
  2. Unbiased statistics. Food clips are chosen because they mention food, so visual rates (Q1, Q4, Q6) are computed on the random clips. The margin over 150 covers clips that fail to download.
- Output: `selected_clips.csv` with `video_id, yt_clip_link, movie_name, year, food_in_description, food_in_subtitles, reason`. `reason` is `food_description` or `random_control`. The file we used has 955 clips: 805 food clips and 150 control clips.

## Step 2. Download the clips and extract frames (`download_frames.py`)

```bash
cd vision
python3 scripts/download_frames.py --clips selected_clips.csv --out data --limit 10   # test
python3 scripts/download_frames.py --clips selected_clips.csv --out data              # full run
```

For each clip the script:

1. Downloads the video only, at 480p or less (`-f "bv*[height<=480]/bv*/b"`). We do not need the audio.
2. Drops the last 10 seconds, where Movieclips puts a promotional end card.
3. Extracts one frame every 2 seconds, named `<video_id>_<second>.jpg` (for example `jypAc6XYFfA_0042.jpg`), so each frame can be traced back to its clip and second.
4. Deletes the video (unless `--keep-videos`) and writes a line in `data/download_log.csv` (`video_id, status, n_frames, seconds, error`).

Unavailable clips are logged and skipped. Running the script again continues where it stopped. If YouTube asks to sign in, add `--cookies-from-browser firefox`.

Result: 764 of the 955 clips downloaded (632 food clips and 132 control clips), 59,720 frames, 1.8 GB. That is about 78 frames per clip. The other 191 clips failed: videos removed or not available, and YouTube blocking the downloads (HTTP 403, "use a VPN or a proxy").

## Step 3. Score every frame (`score_frames.py`)

Food is on screen for only a few seconds of a scene, so most frames show none. Before choosing frames, a generic detector (v0) scores all of them. It only helps us find frames worth annotating.

```bash
cd vision
.venv/bin/python scripts/score_frames.py --frames /path/to/data/frames --model models/yolo11n.pt --out data/frame_scores.csv
```

- Model: YOLO11n pre-trained on COCO (`yolo11n.pt`), without fine-tuning.
- Classes: the 14 COCO classes that are food, drink or tableware: pizza, hot dog, sandwich, donut, cake, banana, apple, orange, broccoli, carrot, bottle, wine glass, cup, bowl.
- Threshold: confidence 0.15 or more. It is low because a missed food frame costs us more than a wrong box, and annotators remove wrong boxes later.
- Score: the highest box confidence in the frame, with containers (bottle, wine glass, cup, bowl) counted half. The full run showed that the half weight was a mistake (see below). Step 4 recomputes the score from the raw confidences.
- Output: `frame_scores.csv`, one row per frame: `frame, video_id, second, n_boxes, score, top_label, labels`. `labels` lists every box as `label:confidence`.
- If the output file exists, clips already in it are skipped.
- Speed: about 70 frames per second on an RTX 4060 laptop GPU.

### Full run (2026-11-23): 764 clips, 59,720 frames, about 15 minutes on the GPU

| | Food clips (`food_description`) | Control clips (`random_control`) |
|---|---|---|
| Clips | 632 | 132 |
| At least 1 frame with score ≥ 0.25 | 497 (79%) | 67 (51%) |
| At least 1 frame with score ≥ 0.40 | 311 (49%) | 28 (21%) |

- 5,335 frames (8.9%) score 0.25 or more, and 1,870 (3.1%) score 0.40 or more.
- Food clips are about twice as likely to show food as control clips, but about half of them have no frame at 0.40 or more.
- Cup, bottle, wine glass and bowl are the top label in 80% of the frames that score 0.25 or more. Pizza and cake are the most frequent foods.

What we learned:

- Containers are the most reliable signal, not the weakest. Cups, bottles and glasses usually mean a meal or a drinking scene, and three of the project classes are drinks. That is why step 4 counts them fully.
- COCO food classes appear in dark or abstract frames, for example "pizza" on an explosion or "banana" in a dark room. These frames are useful negatives.
- Frames between 0.15 and 0.40 still show food in about 30% of cases, so step 4 keeps some of them.

COCO has no class for fries, meat dishes, pasta or salad, and it cannot tell alcoholic drinks from soft drinks. So step 4 also keeps some low-scoring frames from food clips, and the fine-tuned detector (v1) is trained on the project classes.

## Step 4. Choose the frames to annotate (`select_frames.py`)

```bash
cd vision
python3 scripts/select_frames.py --scores data/frame_scores.csv \
    --clips /path/to/selected_clips.csv --frames /path/to/data/frames \
    --out /path/to/annotation_v3 --n-batches 15 --dry-run   # remove --dry-run to copy the frames
```

Rules:

1. Score: the highest raw box confidence in the frame. Containers count fully.
2. No time cut at the end of the clips (`--end-cut 0`). An earlier version dropped the last 20 seconds, but that removed 423 high-scoring frames from 184 clips. In 24 of them only 3 were end cards, and they appeared from 4 to 14 seconds before the end, so no time cut separates them from real scenes. End cards that remain are marked null during annotation.
3. Each clip is assigned to train, val or test (70/15/15) before choosing frames, separately for food and control clips. All the frames of a clip stay in the same split, so near-identical frames never end up in both train and test.
4. Three groups, with a maximum per clip and at least 6 seconds between two frames of the same clip:

   | Group | Rule | Share | Per clip |
   |---|---|---|---|
   | positive | score ≥ 0.40 | 70% | up to 3 |
   | uncertain | 0.15 ≤ score < 0.40 | 15% | up to 1 |
   | negative | no box | 15% | up to 1, half from control clips |

5. Among positives, frames whose top label is a food class go first, then containers, so every food class COCO can see is included.
6. `shared_50` (annotated by all three members) is filled first. The other 1,500 frames are split into `--n-batches` batches (`batch_01`, `batch_02`, …). We use 15 batches of 100 so they can be shared out unevenly. With the same seed, changing `--n-batches` gives the same frames, the same `shared_50` and the same splits; only the batch names change.
7. Output: `manifest.csv` with `frame, video_id, second, batch, split, stratum, reason, score, top_label`. The script refuses to overwrite an existing folder.

Result (seed 42, no end cut): 1,550 frames from 664 clips.

- Groups: 1,085 positive, 232 uncertain, 233 negative.
- Splits: 1,089 train, 238 val, 223 test.

The next figures were measured on the version with the 20-second cut. The other rules are the same, so they should be close:

- Positives are still mostly drinks and tableware: 934 container frames against 151 food-class frames. Under these rules only 151 food-class frames exist.
- On 24 random positives (one reviewer), 15 or 16 show food or drink, about 65%. With the first batches it was 5–10%. No end card appeared.

## Step 5. Pre-labels for Roboflow (`make_prelabels.py`)

The generic model draws the first boxes, and annotators only correct them.

```bash
cd vision
.venv/bin/python scripts/make_prelabels.py --batches /path/to/annotation_v3 \
    --frames /path/to/data/frames --out /path/to/annotation_v3_prelabels
```

- `frame_scores.csv` has no boxes, only labels and confidences, so the script runs the model again on the 1,500 frames (about 30 seconds).
- COCO classes are translated to the classes of `vision/configs/dataset.yaml`:

  | COCO | Project class |
  |---|---|
  | pizza | pizza |
  | sandwich | burger/sandwich |
  | hot dog | hot dog |
  | broccoli, carrot | salad/vegetables |
  | banana, apple, orange | fruit |
  | donut, cake | cake/dessert |
  | cup | hot drink |
  | wine glass | alcoholic drink |
  | bottle | soft drink/bottle |

  Bowl has no match and is dropped.
- Threshold: 0.25, higher than in step 3, so annotators delete fewer wrong boxes.
- `shared_50` gets no pre-labels. If the three annotators started from the same boxes, their agreement would look better than it is.
- Output: one folder per batch with the images, one YOLO `.txt` per image (empty when there is no box), `data.yaml` and `classes.txt`.

Result: 1,163 of the 1,500 frames have at least one box.

| Class | Boxes |
|---|---|
| hot drink | 947 |
| soft drink/bottle | 760 |
| alcoholic drink | 326 |
| cake/dessert | 157 |
| fruit | 70 |
| pizza | 66 |
| hot dog | 25 |
| salad/vegetables | 17 |
| burger/sandwich | 11 |

Visual check on 12 frames:

- The boxes are in the right place.
- The class is often wrong for drinks. COCO "cup" also covers water glasses and tumblers, which become "hot drink". A whisky bottle became "soft drink/bottle".
- Some boxes are false, for example a large "cake/dessert" box on a creature's skin.

Every pre-label has to be checked by an annotator.

## Step 6. Annotation in Roboflow

The batches were uploaded to a private Roboflow project and annotated there. The pre-labels of step 5 use the 13 starting classes of `dataset.yaml`. In Roboflow the classes were reduced to 11, the same categories the pipeline uses in `dbt/seeds/food_dictionary.csv`:

pizza, burger-sandwich, hot dog, salad-vegetables, fruit, cake-dessert, other food, soup, hot drink, alcoholic drink, soft drink-bottle.

- `other food` groups fries, bread/pastry, meat dishes and pasta/noodles.
- `soup` is new. It was not among the 13 starting classes.
- `/` in the class names became `-`.
- End cards and frames without food are marked null.

## Step 7. Training v1

v0 is YOLO11n pre-trained on COCO, run locally on the laptop GPU (steps 3 and 5). v1 is trained and served in Roboflow on the annotated frames, with the 11 classes. Its metrics, the threshold chosen on validation and the way the pipeline calls it are still to be documented. Once integrated, v1 is registered as a new version in `dim_detection_method`.

## Sharing and versioning

- Frames come from copyrighted films. They are shared only inside the team (shared Drive folder "Tasty Screen" and the private Roboflow project) and never pushed to GitHub. The same goes for videos, model weights and Roboflow exports with images.
