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
