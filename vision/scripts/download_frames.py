"""Download the clips of selected_clips.csv and extract one frame every 2 seconds.

Needs yt-dlp, ffmpeg and ffprobe. yt-dlp works better with Deno installed.

    python3 scripts/download_frames.py --clips selected_clips.csv --out data

For each clip it downloads the video without audio (480p or less), cuts the last
10 seconds (the Movieclips end card), saves the frames as
frames/<video_id>/<video_id>_<second>.jpg and deletes the video (unless --keep-videos).
Each clip gets a line in data/download_log.csv. Clips already logged as ok are
skipped, so the script can be stopped and started again.
"""
import argparse
import csv
import shutil
import subprocess
import time
from pathlib import Path

FPS_STEP = 2   # seconds between two frames
DROP_END = 10  # seconds cut at the end of each clip

p = argparse.ArgumentParser()
p.add_argument("--clips", default="selected_clips.csv")
p.add_argument("--out", default="data")
p.add_argument("--limit", type=int, default=0, help="process only N clips (0 = all), for testing")
p.add_argument("--keep-videos", action="store_true")
p.add_argument("--cookies-from-browser", default="", help="e.g. firefox, if YouTube asks to sign in")
args = p.parse_args()

out = Path(args.out)
videos, frames = out / "videos", out / "frames"
videos.mkdir(parents=True, exist_ok=True)
frames.mkdir(parents=True, exist_ok=True)
log_path = out / "download_log.csv"
done = set()
if log_path.exists():
    with open(log_path) as f:
        done = {r["video_id"] for r in csv.DictReader(f) if r["status"] == "ok"}

with open(args.clips) as f:
    clips = list(csv.DictReader(f))
if args.limit:
    clips = clips[: args.limit]

new_log = not log_path.exists()
log = open(log_path, "a", newline="")
w = csv.writer(log)
if new_log:
    w.writerow(["video_id", "status", "n_frames", "seconds", "error"])


def extract(video_path: Path, vid: str) -> int:
    dur = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video_path)],
        capture_output=True, text=True, check=True).stdout.strip())
    keep = max(dur - DROP_END, FPS_STEP)
    target = frames / vid
    tmp = target.with_name(vid + "_tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    subprocess.run(["ffmpeg", "-loglevel", "error", "-t", f"{keep:.2f}", "-i", str(video_path),
                    "-vf", f"fps=1/{FPS_STEP}", "-q:v", "3", str(tmp / "%04d.jpg")], check=True)
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir()
    n = 0
    for img in sorted(tmp.glob("*.jpg")):
        second = (int(img.stem) - 1) * FPS_STEP
        img.rename(target / f"{vid}_{second:04d}.jpg")
        n += 1
    tmp.rmdir()
    return n


for i, c in enumerate(clips, 1):
    vid = c["video_id"]
    if vid in done:
        continue
    t0 = time.time()
    cmd = ["yt-dlp", "-q", "--no-warnings", "-f", "bv*[height<=480]/bv*/b",
           "-o", str(videos / "%(id)s.%(ext)s"), c["yt_clip_link"]]
    if args.cookies_from_browser:
        cmd[1:1] = ["--cookies-from-browser", args.cookies_from_browser]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
        files = list(videos.glob(vid + ".*"))
        if r.returncode != 0 or not files:
            raise RuntimeError((r.stderr.strip().splitlines() or ["download failed"])[-1][:200])
        n = extract(files[0], vid)
        if not args.keep_videos:
            files[0].unlink()
        w.writerow([vid, "ok", n, round(time.time() - t0, 1), ""])
        print(f"[{i}/{len(clips)}] {vid}: {n} frames")
    except Exception as e:  # deleted or blocked videos: log the error and go on
        w.writerow([vid, "error", 0, round(time.time() - t0, 1), str(e)])
        print(f"[{i}/{len(clips)}] {vid}: ERROR {e}")
    log.flush()

log.close()
print(f"Done. Log: {log_path}")
