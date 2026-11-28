"""Bronze: load the next CinePile clips, unchanged, into bronze.cinepile_rows.

sample: the versioned offline sample in sample_data/cinepile/ (no network).
full:   the v2 Parquet files from Hugging Face at a pinned revision. CinePile is
        gated, so the HF_TOKEN environment variable must hold a read token.

Weekly increment (docs/data_quality_rules.md, section I): each run takes at most
--clips-per-run clips that no other batch of the same mode has loaded, in a fixed
hash order. Every question row of those clips is loaded as it is in the source.
"""
import hashlib
import os
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.parquet as pq

from pipeline.common import SAMPLE_DIR, connect, log_file, parse_args

from pipeline.sources import CINEPILE_REPO as REPO_ID, CINEPILE_REVISION as REVISION
COLUMNS = ["movie_name", "year", "genre", "yt_clip_title", "yt_clip_link", "movie_scene",
           "subtitles", "question", "choices", "answer_key", "answer_key_position",
           "question_category", "hard_split", "visual_reliance", "videoID"]


def source_files(mode):
    if mode == "sample":
        return sorted((SAMPLE_DIR / "cinepile").glob("*.parquet")), "sample_data/cinepile"
    from huggingface_hub import snapshot_download
    folder = snapshot_download(REPO_ID, repo_type="dataset", revision=REVISION,
                               allow_patterns=["v2/*.parquet"], token=os.environ.get("HF_TOKEN"))
    return sorted(Path(folder, "v2").glob("*.parquet")), f"hf://{REPO_ID}@{REVISION}"


def check_new_revision():
    """I4: CinePile is almost static, so we only *report* a new revision on the Hub.
    The pipeline keeps reading the pinned REVISION until someone updates it on purpose."""
    from huggingface_hub import HfApi
    latest = HfApi().dataset_info(REPO_ID, token=os.environ.get("HF_TOKEN")).sha
    if latest != REVISION:
        print(f"WARNING: CinePile has a new revision {latest} (pipeline pinned to {REVISION}). "
              "Review it, then update CINEPILE_REVISION in pipeline/sources.py to ingest it.")
    else:
        print(f"CinePile revision unchanged ({REVISION[:12]}…)")


def clip_order(link):
    """I2: a fixed pseudo-random order, so every run picks the same 'next' clips."""
    return hashlib.md5(link.encode()).hexdigest()


def select_new_clips(cur, all_links, mode, batch, limit):
    """I1-I3: clips that no *other* batch of this mode has loaded, in hash order,
    at most `limit` of them (0 = all). The batch's own rows do not count, so
    re-running a batch picks the same clips again (idempotent)."""
    cur.execute("SELECT DISTINCT yt_clip_link FROM bronze.cinepile_rows "
                "WHERE batch_id LIKE %s AND batch_id <> %s", (f"{mode}\\_%", batch))
    done = {link for (link,) in cur.fetchall()}
    new = sorted((l for l in all_links if l not in done), key=clip_order)
    if limit:
        new = new[:limit]
    print(f"clips in source: {len(all_links):,}; loaded by earlier batches: {len(done):,}; "
          f"taken this run: {len(new):,}")
    return set(new)


def main():
    args = parse_args(__doc__)
    if args.mode == "full":
        check_new_revision()
    files, origin = source_files(args.mode)
    if not files:
        raise SystemExit(f"No Parquet files found for mode={args.mode}")

    # Reading only the link column first keeps memory low on the full dataset.
    all_links = set()
    for f in files:
        all_links |= set(pc.unique(pq.read_table(f, columns=["yt_clip_link"])["yt_clip_link"]).to_pylist())
    all_links.discard(None)

    insert = f"""INSERT INTO bronze.cinepile_rows
                 (batch_id, source_file, source_row, {", ".join(c if c != "videoID" else "video_id" for c in COLUMNS)})
                 VALUES ({", ".join(["%s"] * (len(COLUMNS) + 3))})"""
    with connect() as conn, conn.cursor() as cur:
        chosen = select_new_clips(cur, all_links, args.mode, args.batch, args.clips_per_run)
        # Re-running the same batch replaces its rows (idempotent).
        cur.execute("DELETE FROM bronze.cinepile_rows WHERE batch_id = %s", (args.batch,))
        cur.execute("DELETE FROM bronze.ingestion_log WHERE batch_id = %s AND source = 'cinepile'",
                    (args.batch,))
        print(f"CinePile ({args.mode}) -> bronze.cinepile_rows, batch {args.batch}")
        for f in files:
            offset, rows = 0, 0
            for chunk in pq.ParquetFile(f).iter_batches(batch_size=5000, columns=COLUMNS):
                for i, rec in enumerate(chunk.to_pylist()):
                    if rec["yt_clip_link"] in chosen:
                        cur.execute(insert, [args.batch, f.name, offset + i] + [rec[c] for c in COLUMNS])
                        rows += 1
                offset += chunk.num_rows
            log_file(cur, args.batch, "cinepile", args.mode, origin, f, rows)


if __name__ == "__main__":
    main()
