"""Build the versioned offline sample in sample_data/ (step A1).

The script chooses the clips and builds the files from pinned inputs only, so
anyone with access to CinePile gets the same sample:
  - CinePile v2 at the revision in pipeline/sources.py (gated: needs HF_TOKEN)
  - the SR Legacy zip, checked against the sha256 in pipeline/sources.py
  - dbt/seeds/: the food dictionary, aliases and exclusion phrases

Run from the repository root:

    python scripts/make_sample.py                  # downloads what is not cached
    python scripts/make_sample.py --usda-zip data/raw/usda_sr_legacy/FoodData_Central_sr_legacy_food_csv_2018-04.zip

Clips (written to cinepile/sample_clips.csv with their role):
  - 4 edge cases: no movie_name, with year = -1 or a valid year, and a title
    that does or does not contain "(YYYY)" (one clip per combination)
  - 40 food clips: a food alias in the <visual descriptions> lines, the same
    rule the pipeline uses for DESCRIBED (aliases minus exclusion phrases)
  - 10 control clips: no food alias in the visual descriptions
Every question row of each clip is kept, so the "one row per question" duplication
of the source is preserved and the pipeline must deduplicate it (rule C1).
"""
import argparse
import hashlib
import io
import os
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from huggingface_hub import snapshot_download

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # to import pipeline/ from scripts/
from pipeline.sources import CINEPILE_REPO, CINEPILE_REVISION, USDA_URL, USDA_ZIP_SHA256

SEEDS = Path("dbt/seeds")


def cinepile_files():
    """CinePile v2 Parquet files at the pinned revision (from the local cache if present)."""
    folder = snapshot_download(CINEPILE_REPO, repo_type="dataset", revision=CINEPILE_REVISION,
                               allow_patterns=["v2/*.parquet"], token=os.environ.get("HF_TOKEN"))
    return sorted(Path(folder, "v2").glob("*.parquet"))


def one_row_per_clip(files):
    """The columns needed to choose, one row per clip, file by file to save memory."""
    columns = ["yt_clip_link", "yt_clip_title", "movie_name", "year", "movie_scene"]
    parts = [pq.read_table(f, columns=columns).to_pandas().drop_duplicates("yt_clip_link") for f in files]
    return pd.concat(parts).drop_duplicates("yt_clip_link").dropna(subset=["yt_clip_link"])


def food_regex():
    """Same rule as dbt/models/silver/stg_text_refs.sql: whole words, longest alias first,
    after removing the exclusion phrases."""
    words = lambda col: sorted(col.str.lower(), key=lambda w: (-len(w), w))
    aliases = words(pd.read_csv(SEEDS / "food_aliases.csv").alias)
    exclusions = words(pd.read_csv(SEEDS / "food_exclusions.csv").phrase)
    alias_re = re.compile(r"\b(" + "|".join(map(re.escape, aliases)) + r")\b", re.I)
    exclusion_re = re.compile(r"\b(" + "|".join(map(re.escape, exclusions)) + r")\b", re.I)
    return alias_re, exclusion_re


def visual_descriptions(scene):
    """Only the <visual descriptions> lines of movie_scene (rule C6)."""
    return "\n".join(line[len("<visual descriptions>"):] for line in str(scene).split("\n")
                     if line.startswith("<visual descriptions>"))


def choose_clips(clips, n_food, n_control, seed):
    no_name = clips[clips.movie_name.isna()]
    title_year = no_name.yt_clip_title.str.contains(r"^.+? \(\d{4}\)", regex=True, na=False)
    edge = pd.concat([
        no_name[(no_name.year == -1) & title_year].head(1),    # year -1, recoverable from title
        no_name[(no_name.year == -1) & ~title_year].head(1),   # year -1, not recoverable
        no_name[(no_name.year != -1) & title_year].head(1),    # name missing, year valid
        no_name[(no_name.year != -1) & ~title_year].head(1),   # name missing, not recoverable
    ])

    alias_re, exclusion_re = food_regex()
    text = clips.movie_scene.map(visual_descriptions).map(lambda t: exclusion_re.sub(" ", t))
    has_food = text.map(lambda t: alias_re.search(t) is not None)
    # Sorted by link before sampling, so the result does not depend on the file order.
    rest = clips.assign(has_food=has_food)
    rest = rest[~rest.yt_clip_link.isin(edge.yt_clip_link)].sort_values("yt_clip_link")
    food = rest[rest.has_food].sample(n_food, random_state=seed)
    control = rest[~rest.has_food].sample(n_control, random_state=seed)

    roles = {**{l: "edge_case" for l in edge.yt_clip_link}, **{l: "food" for l in food.yt_clip_link},
             **{l: "control" for l in control.yt_clip_link}}
    chosen = pd.DataFrame({"yt_clip_link": sorted(roles)})
    chosen["role"] = chosen.yt_clip_link.map(roles)
    print(f"clips in CinePile: {len(clips):,}; with food in the descriptions: {int(has_food.sum()):,}; "
          f"chosen: {chosen.role.value_counts().to_dict()}")
    return chosen


def build_cinepile(files, chosen, out):
    """Every row of the chosen clips, file by file so the full dataset never sits in memory."""
    links = pa.array(chosen.yt_clip_link)
    parts = []
    for f in files:
        t = pq.read_table(f)
        parts.append(t.filter(pc.is_in(t["yt_clip_link"], value_set=links)))
        del t
    sample = pa.concat_tables(parts)
    pq.write_table(sample, out / "cinepile" / "cinepile_sample.parquet", compression="zstd")
    chosen.to_csv(out / "cinepile" / "sample_clips.csv", index=False)
    print(f"CinePile sample: {sample.num_rows} rows, {len(chosen)} clips")


def build_usda(zip_path, out):
    """Keep only the foods of our dictionary; nutrient and category lists stay complete."""
    data = Path(zip_path).read_bytes() if zip_path else urllib.request.urlopen(USDA_URL, timeout=120).read()
    if hashlib.sha256(data).hexdigest() != USDA_ZIP_SHA256:
        raise SystemExit("SR Legacy zip sha256 does not match pipeline/sources.py")
    archive = zipfile.ZipFile(io.BytesIO(data))
    members = {Path(m).name: m for m in archive.namelist()}

    ids = set(pd.read_csv(SEEDS / "food_dictionary.csv").fdc_id)
    for name in ["food.csv", "food_nutrient.csv"]:
        df = pd.read_csv(io.BytesIO(archive.read(members[name])), dtype=str)
        df[df.fdc_id.astype(int).isin(ids)].to_csv(out / "usda" / name, index=False)
    for name in ["nutrient.csv", "food_category.csv"]:
        (out / "usda" / name).write_bytes(archive.read(members[name]))
    print(f"USDA sample: {len(ids)} foods")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default="sample_data", help="output folder (another one to compare)")
    p.add_argument("--usda-zip", help="local copy of the SR Legacy zip (default: download it)")
    p.add_argument("--n-food", type=int, default=40)
    p.add_argument("--n-control", type=int, default=10)
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()

    out = Path(args.out)
    (out / "cinepile").mkdir(parents=True, exist_ok=True)
    (out / "usda").mkdir(parents=True, exist_ok=True)
    files = cinepile_files()
    chosen = choose_clips(one_row_per_clip(files), args.n_food, args.n_control, args.seed)
    build_cinepile(files, chosen, out)
    build_usda(args.usda_zip, out)

    # checksums for sample_data/README.md
    for f in sorted(out.rglob("*")):
        if f.suffix in {".csv", ".parquet"}:
            print(hashlib.sha256(f.read_bytes()).hexdigest(), f)


if __name__ == "__main__":
    main()
