# Website data (sample)

The weekly DAG will publish these files to a cloud bucket after `dbt_gold`. The website reads them on each request, so new detections show up after a pipeline run without a commit. The files here have the same shape and are for building the site before real data exists. Regenerate them with `python scripts/make_website_sample.py`.

They are examples, and every file has `"sample": true`:
- **Real:** the movies, years and clip links, taken from `sample_data/`.
- **Made up:** the timestamps, boxes and confidences.
- **Placeholders:** the images, at the size of a real frame.

`soup` has no frames, so the empty state can be tested.

## `index.json`

| Field | Meaning |
|---|---|
| `updated_at` | When the DAG last published (UTC, ISO 8601) |
| `model_version` | Detector that produced the boxes |
| `categories[]` | The 11 categories, in seed order |
| `categories[].slug` | Name from `dbt/seeds/food_categories.csv` with spaces as hyphens (`hot dog` → `hot-dog`); also the file name and the page URL |
| `categories[].name` | Name as in the seed |
| `categories[].is_beverage` | From the seed |
| `categories[].frames`, `.movies` | How many published frames and distinct movies the category has |

## `categories/<slug>.json`

The same `slug`, `name`, `is_beverage` and `updated_at`, plus `frames[]`:

| Field | Meaning |
|---|---|
| `id` | Stable frame ID |
| `image` | Full URL of the frame in the bucket |
| `width`, `height` | Image size in pixels, so the page can keep the aspect ratio |
| `movie`, `year`, `clip_link` | Where the frame comes from |
| `timestamp_sec` | Second of the clip |
| `youtube_link` | `clip_link` that opens at `timestamp_sec` (`&t=<second>s`) |
| `detections[]` | `label`, `confidence` (0–1) and the box: `x`, `y` (top-left corner), `width`, `height`, all as fractions of the image (0–1) |

## `movies.json`

For browsing by movie. `sample`, `updated_at` and `movies[]`, with the movies that have most frames first:

| Field | Meaning |
|---|---|
| `movie`, `year` | The movie |
| `frames`, `clips` | How many published frames and distinct clips it has |
| `categories[]` | `slug` and number of `frames` of each category found in the movie, in seed order |
| `frame_list[]` | `id`, `image`, `clip_link`, `timestamp_sec`, `youtube_link` and `categories` (slugs) of each frame. The boxes are in the category files, under the same `id` |

## `stats.json`

The answers to the business questions, computed from gold with the queries of `sql/03_business_queries.sql` (`pipeline/site_stats.py`). Same shape as the `research.json` of the `/research` page. There is no example file here; the real one is in the bucket.

| Field | Meaning |
|---|---|
| `stats` | `food_categories`, `scenes_analysed`, `movies_analysed`, `frames_analysed` (all frames the detector looked at), `annotated_frames` (frames with at least one box), `mentions_found`, `described_found` |
| `answers.q1` | `category`, `appearances`: categories shown on screen most often |
| `answers.q2` | `food`, `mentions`: top 20 foods mentioned in dialogue |
| `answers.q3` | `movie`, `clip_title`, `category`, `foods_mentioned[]`: scenes where a category is both mentioned and shown |
| `answers.q4` | `genre`, `scenes`, `references`, `refs_per_100_scenes`: food references per 100 scenes by genre |
| `answers.q5` | `category`, `genres[]`: genres where each category appears |
| `answers.q6` | `movie`, `year`, `genre`, `references`, `foods`, `categories`, `scenes`: top 10 movies by food references |
| `answers.q7` | `kind` (`beverage` or `solid food`), `appearances` |
