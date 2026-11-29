"""Choose the frames to annotate from the scores of score_frames.py.

    python scripts/select_frames.py --scores data/frame_scores.csv \
        --clips /path/to/selected_clips.csv --frames /path/to/data/frames \
        --out /path/to/annotation_v3 --n-batches 15 [--dry-run]

Rules (details in docs/frame_dataset.md, step 4):
  1. Score = highest box confidence in the frame. Containers count fully.
  2. No time cut at the end of the clips by default (--end-cut 0). End cards
     that remain are marked null during annotation.
  3. Each clip goes to train, val or test (70/15/15) before any frame is chosen.
  4. Three groups, with a maximum per clip and at least 6 s between frames:
       positive   score >= 0.40          70%   up to 3 per clip
       uncertain  0.15 <= score < 0.40   15%   up to 1 per clip
       negative   no box                 15%   up to 1 per clip, half from control clips
  5. Among positives, food classes go before containers (cup, bottle...).
  6. shared_50 is filled first (all annotators), then batch_01, batch_02, ...
"""
import argparse
import csv
import random
import shutil
from collections import defaultdict
from pathlib import Path

CONTAINERS = {"bottle", "wine glass", "cup", "bowl"}

p = argparse.ArgumentParser()
p.add_argument("--scores", required=True)
p.add_argument("--clips", required=True, help="selected_clips.csv, says if a clip is food_description or random_control")
p.add_argument("--frames", required=True)
p.add_argument("--out", default="annotation_v2")
p.add_argument("--total", type=int, default=1550)
p.add_argument("--shared", type=int, default=50)
p.add_argument("--n-batches", type=int, default=3)
p.add_argument("--end-cut", type=int, default=0, help="seconds to drop at the end of each clip")
p.add_argument("--seed", type=int, default=42)
p.add_argument("--dry-run", action="store_true", help="print the counts, copy nothing")
args = p.parse_args()
rng = random.Random(args.seed)

reason = {r["video_id"]: r["reason"] for r in csv.DictReader(open(args.clips))}

# 1. Recompute the score from the labels column, without the half weight.
by_clip = defaultdict(list)
for r in csv.DictReader(open(args.scores)):
    boxes = [(lab, float(c)) for lab, c in (x.rsplit(":", 1) for x in r["labels"].split(";") if x)]
    r["second"] = int(r["second"])
    r["score"] = max((c for _, c in boxes), default=0.0)
    r["top"] = max(boxes, key=lambda b: b[1])[0] if boxes else ""
    by_clip[r["video_id"]].append(r)

# 2. Drop the last --end-cut seconds of each clip (0 = keep everything).
for vid, rows in by_clip.items():
    end = max(r["second"] for r in rows)
    by_clip[vid] = sorted((r for r in rows if r["second"] <= end - args.end_cut), key=lambda r: r["second"])

# 3. Split by clip. Food and control clips are split separately so every split has both.
split = {}
for group in ("food_description", "random_control"):
    vids = sorted(v for v in by_clip if reason.get(v) == group)
    rng.shuffle(vids)
    n = len(vids)
    for i, v in enumerate(vids):
        split[v] = "train" if i < 0.70 * n else "val" if i < 0.85 * n else "test"


def pick(rows, k, gap=6):
    """Up to k frames of one clip, highest score first, at least `gap` seconds apart."""
    chosen = []
    for r in sorted(rows, key=lambda r: -r["score"]):
        if len(chosen) < k and all(abs(r["second"] - c["second"]) >= gap for c in chosen):
            chosen.append(r)
    return chosen


# 4. Candidates for each group.
positive, uncertain, neg_food, neg_ctrl = [], [], [], []
for vid, rows in by_clip.items():
    positive += pick([r for r in rows if r["score"] >= 0.40], 3)
    uncertain += pick([r for r in rows if 0.15 <= r["score"] < 0.40], 1)
    empty = [r for r in rows if r["score"] == 0]
    if empty:
        (neg_ctrl if reason.get(vid) == "random_control" else neg_food).append(rng.choice(empty))

n_pos = round(args.total * 0.70)
n_unc = round(args.total * 0.15)
n_neg = args.total - n_pos - n_unc

# 5. Shuffle, then put food classes before containers (sort keeps the shuffled order).
rng.shuffle(positive)
positive.sort(key=lambda r: r["top"] in CONTAINERS)
rng.shuffle(uncertain)
rng.shuffle(neg_food)
rng.shuffle(neg_ctrl)
selected = (
    [dict(r, stratum="positive") for r in positive[:n_pos]]
    + [dict(r, stratum="uncertain") for r in uncertain[:n_unc]]
    + [dict(r, stratum="negative") for r in neg_ctrl[: n_neg // 2]]
    + [dict(r, stratum="negative") for r in neg_food[: n_neg - min(len(neg_ctrl), n_neg // 2)]]
)

# 6. Assign the frames to shared_50 and to the batches.
rng.shuffle(selected)
batches = ["shared_50"] * args.shared
rest = len(selected) - args.shared
for b in range(args.n_batches):
    batches += [f"batch_{b + 1:02d}"] *(rest // args.n_batches + (b < rest % args.n_batches))

print(f"candidates: {len(positive)} positive, {len(uncertain)} uncertain, "
      f"{len(neg_food)} + {len(neg_ctrl)} negative (food clips + control clips)")
count = defaultdict(int)
for r, b in zip(selected, batches):
    r["batch"], r["split"] = b, split[r["video_id"]]
    count[(b, r["stratum"])] += 1
    count[("split", r["split"])] += 1
for k in sorted(count):
    print(f"  {k[0]:>9} {k[1]:<10} {count[k]}")
print(f"selected {len(selected)} frames from {len({r['video_id'] for r in selected})} clips")
if args.dry_run:
    raise SystemExit

out = Path(args.out)
if out.exists():
    raise SystemExit(f"{out} already exists: choose another --out, nothing was overwritten")
out.mkdir(parents=True)
with (out / "manifest.csv").open("w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["frame", "video_id", "second", "batch", "split", "stratum", "reason", "score", "top_label"])
    for r in selected:
        (out / r["batch"]).mkdir(exist_ok=True)
        shutil.copy2(Path(args.frames) / r["video_id"] / r["frame"], out / r["batch"] / r["frame"])
        w.writerow([r["frame"], r["video_id"], r["second"], r["batch"], r["split"], r["stratum"],
                    reason.get(r["video_id"], ""), r["score"], r["top"]])
print(f"wrote {out}/manifest.csv")
