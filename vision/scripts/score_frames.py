"""Score every frame for food with YOLO11n pre-trained on COCO (v0).

We use the scores to choose which frames to annotate. This is not the final
detector: COCO has no class for fries, pasta or meat, for example.

    python scripts/score_frames.py --frames /path/to/data/frames --out frame_scores.csv
    python scripts/score_frames.py --frames ... --out pilot.csv --clips jypAc6XYFfA ts4gt7f_rek

Writes one row per frame. If the output file exists, clips already in it are skipped.
"""
import argparse
import csv
from pathlib import Path

from ultralytics import YOLO

# The 14 COCO classes that are food, drink or tableware (id -> name).
FOOD = {
    39: "bottle", 40: "wine glass", 41: "cup", 45: "bowl",
    46: "banana", 47: "apple", 48: "sandwich", 49: "orange", 50: "broccoli",
    51: "carrot", 52: "hot dog", 53: "pizza", 54: "donut", 55: "cake",
}
# In the score column, containers count half. The full run showed this was a
# mistake, so select_frames.py recomputes the score from the labels column.
CONTAINERS = {39, 40, 41, 45}

p = argparse.ArgumentParser()
p.add_argument("--frames", required=True, help="folder with one sub-folder of .jpg per clip")
p.add_argument("--out", default="frame_scores.csv")
p.add_argument("--clips", nargs="*", help="only these video_ids (default: all)")
p.add_argument("--model", default="yolo11n.pt")
p.add_argument("--conf", type=float, default=0.15, help="kept low: a missed food frame costs more than a false box")
args = p.parse_args()

frames = Path(args.frames)
out = Path(args.out)
out.parent.mkdir(parents=True, exist_ok=True)
clips = args.clips or sorted(d.name for d in frames.iterdir() if d.is_dir())

done = set()
if out.exists():
    done = {row["video_id"] for row in csv.DictReader(out.open())}

model = YOLO(args.model)
with out.open("a", newline="") as fh:
    writer = csv.writer(fh)
    if not done:
        writer.writerow(["frame", "video_id", "second", "n_boxes", "score", "top_label", "labels"])
    for i, vid in enumerate(clips, 1):
        if vid in done:
            continue
        images = sorted((frames / vid).glob("*.jpg"))
        # stream=True yields one result at a time instead of keeping them all in memory.
        results = model.predict(images, classes=list(FOOD), conf=args.conf, stream=True, verbose=False)
        for img, r in zip(images, results):
            ids = [int(c) for c in r.boxes.cls]
            confs = [round(float(c), 3) for c in r.boxes.conf]
            weighted = [c * (0.5 if k in CONTAINERS else 1) for k, c in zip(ids, confs)]
            best = max(range(len(ids)), key=lambda j: weighted[j], default=None)
            writer.writerow([
                img.name, vid, int(img.stem.rsplit("_", 1)[1]), len(ids),
                round(weighted[best], 3) if best is not None else 0,
                FOOD[ids[best]] if best is not None else "",
                ";".join(f"{FOOD[k]}:{c}" for k, c in zip(ids, confs)),
            ])
        fh.flush()
        print(f"[{i}/{len(clips)}] {vid}: {len(images)} frames")
