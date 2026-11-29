"""Choose the CinePile clips to download and write selected_clips.csv.

CinePile is gated: accept its conditions on Hugging Face and log in first
(hf auth login).

    python scripts/make_selected_clips.py --random 150

Writes one row per clip:
    video_id, yt_clip_link, movie_name, year, food_in_description, food_in_subtitles, reason
reason is food_description when a food word appears in the <visual descriptions>
lines, or random_control for the random clips without food in the descriptions.
"""
import argparse
import re

import pandas as pd
from datasets import load_dataset

FOOD = (r"\b(?:pizza|burger|hamburger|sandwich|hot dog|fries|salad|steak|chicken|pasta|spaghetti|"
        r"noodles|soup|bread|toast|cake|pie|cookie|donut|doughnut|ice cream|apple|banana|orange|"
        r"coffee|tea|beer|wine|whiskey|champagne|soda|coke|milk|cereal|eggs|bacon|cheese|ribs|"
        r"sushi|popcorn|candy|chocolate|breakfast|lunch|dinner|meal|food|plate|eats|eating|drinks)\b")
STOP = r"chicken dinner"  # "winner, winner, chicken dinner" is not food

p = argparse.ArgumentParser()
p.add_argument("--random", type=int, default=150, help="how many random control clips to add")
p.add_argument("--seed", type=int, default=42)
p.add_argument("--out", default="selected_clips.csv")
args = p.parse_args()

ds = load_dataset("tomg-group-umd/cinepile")
df = pd.concat([ds[s].to_pandas() for s in ds.keys()], ignore_index=True)
clips = df.drop_duplicates("yt_clip_link").copy()
print(f"{len(df):,} rows -> {len(clips):,} clips")


def visual_text(scene):
    lines = [l.replace("<visual descriptions>", "").strip()
             for l in str(scene).split("\n") if l.startswith("<visual descriptions>")]
    return " ".join(lines)


def has_food(text):
    text = re.sub(STOP, " ", str(text), flags=re.I)
    return bool(re.search(FOOD, text, flags=re.I))


clips["visual_text"] = clips["movie_scene"].map(visual_text)
clips["food_in_description"] = clips["visual_text"].map(has_food)
clips["food_in_subtitles"] = clips["subtitles"].map(has_food)
clips["video_id"] = clips["yt_clip_link"].str.extract(r"v=([\w-]{11})", expand=False)
clips = clips.dropna(subset=["video_id"])

food = clips[clips["food_in_description"]].assign(reason="food_description")
rest = clips[~clips["food_in_description"]]
control = rest.sample(n=min(args.random, len(rest)), random_state=args.seed).assign(reason="random_control")

out = pd.concat([food, control])[["video_id", "yt_clip_link", "movie_name", "year",
                                  "food_in_description", "food_in_subtitles", "reason"]]
out.to_csv(args.out, index=False)
print(f"Wrote {args.out}: {len(food)} food clips + {len(control)} random control clips = {len(out)}")
