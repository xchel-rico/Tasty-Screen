# Tasty Screen

An interactive website for exploring food through cinema. It showcases the
visual food detector and the analysis of food mentions in movie dialogue,
linking them so visitors can discover movies through the food they feature.

## What it does

- **Food categories** — a searchable grid of the 11 food categories the
  detector supports, with representative images.
- **Movie scenes** — each category page combines model detections and
  annotated dataset frames, with bounding boxes and links to the clip where
  available. Predictions show confidence; annotated frames are identified as
  such. Includes a decade filter and shuffle for random exploration.
- **Research** — `/research` answers seven business questions about food in
  movies (most-shown categories, most-mentioned foods, genre rates, etc.)
  with charts.

## Stack

React Router (framework mode) + Tailwind CSS + daisyUI, deployed on Vercel.

```bash
npm install
npm run dev      # http://localhost:5173
npm run build
```

## Data

All movie/food content is fetched at request time from a public R2 bucket
published by the data pipeline (`pipeline/publish_site.py` and
`pipeline/site_stats.py`):

- `index.json` — category list with frame/movie counts
- `categories/<slug>.json` — annotated frames per category
- `movies.json` — per-movie breakdowns
- `stats.json` — headline stats and the seven research answers
- `frames/<sha>.jpg` — the frame images

The base URL defaults to the public bucket URL in
`app/lib/site-data.server.ts`; override with the `WEBSITE_DATA_URL` env var.
Human-annotated dataset frames come from `dataset-examples/categories/` and
`dataset-examples/frames/` in the same bucket. Import and publish instructions are in
[docs/roboflow_dataset.md](../docs/roboflow_dataset.md).
