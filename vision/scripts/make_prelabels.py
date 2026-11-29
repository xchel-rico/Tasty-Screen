"""Make pre-labels for Roboflow: v0 boxes translated to the classes of dataset.yaml.

    python scripts/make_prelabels.py --batches /path/to/annotation_v3 \
        --frames /path/to/data/frames --out /path/to/annotation_v3_prelabels

Writes one folder per batch with the images, one YOLO .txt per image
(class x_center y_center width height, from 0 to 1), data.yaml and classes.txt.
A frame without boxes gets an empty .txt.
shared_50 is skipped: if the three annotators started from the same boxes,
the agreement check would look better than it is.
"""
import argparse
import csv
import shutil
from collections import Counter
from pathlib import Path

import yaml
from ultralytics import YOLO

# COCO class id -> project class id (configs/dataset.yaml). Bowl is not mapped.
COCO_TO_PROJECT = {
    53: 0,                  # pizza          -> pizza
    48: 1,                  # sandwich       -> burger/sandwich
    52: 2,                  # hot dog        -> hot dog
    50: 4, 51: 4,           # broccoli, carrot -> salad/vegetables
    46: 5, 47: 5, 49: 5,    # banana, apple, orange -> fruit
    54: 7, 55: 7,           # donut, cake    -> cake/dessert
    41: 10,                 # cup            -> hot drink
    40: 11,                 # wine glass     -> alcoholic drink
    39: 12,                 # bottle         -> soft drink/bottle
}

p = argparse.ArgumentParser()
p.add_argument("--batches", required=True, help="folder made by select_frames.py (has manifest.csv)")
p.add_argument("--frames", required=True)
p.add_argument("--out", required=True)
p.add_argument("--model", default="models/yolo11n.pt")
p.add_argument("--classes", default="configs/dataset.yaml")
p.add_argument("--conf", type=float, default=0.25, help="higher than in score_frames.py, so annotators delete fewer wrong boxes")
args = p.parse_args()

names = yaml.safe_load(open(args.classes))["names"]
names = [names[i] for i in sorted(names)]
manifest = list(csv.DictReader(open(Path(args.batches) / "manifest.csv")))
out = Path(args.out)
if out.exists():
    raise SystemExit(f"{out} already exists: choose another --out, nothing was overwritten")

model = YOLO(args.model)
count = Counter()
for batch in sorted({r["batch"] for r in manifest} - {"shared_50"}):
    folder = out / batch
    folder.mkdir(parents=True)
    (folder / "data.yaml").write_text(yaml.safe_dump({"nc": len(names), "names": names}))
    (folder / "classes.txt").write_text("\n".join(names) + "\n")
    images = [Path(args.frames) / r["video_id"] / r["frame"] for r in manifest if r["batch"] == batch]
    results = model.predict(images, classes=list(COCO_TO_PROJECT), conf=args.conf, stream=True, verbose=False)
    for img, r in zip(images, results):
        shutil.copy2(img, folder / img.name)
        lines = []
        for c, (x, y, w, h) in zip(r.boxes.cls, r.boxes.xywhn.tolist()):
            k = COCO_TO_PROJECT[int(c)]
            lines.append(f"{k} {x:.5f} {y:.5f} {w:.5f} {h:.5f}")
            count[names[k]] += 1
        (folder / f"{img.stem}.txt").write_text("\n".join(lines) + ("\n" if lines else ""))
        count["frames with boxes" if lines else "frames without boxes"] += 1
    print(f"{batch}: {len(images)} images")

for k, v in count.most_common():
    print(f"  {k}: {v}")
