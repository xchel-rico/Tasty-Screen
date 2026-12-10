# Movie Food Annotations API

A small FastAPI service that returns images and bounding-box annotations for a given food class from a Roboflow project. Images stay hosted on Roboflow, so the API only returns links and annotation data and never downloads or stores image files itself. It deploys to Vercel with no extra configuration.

## How it works

For each request, the API:

1. Calls Roboflow's project search endpoint with a `class_name` filter to find images containing that class, along with their hosted URLs and per-class annotation counts.
2. Fetches the full details (bounding boxes, dimensions, thumbnail URL) for each image on the requested page, up to 8 at a time.
3. Returns the combined results as JSON.

Image details are cached in memory per instance. On Vercel, instances are short-lived, so the cache only helps with repeat requests that happen to reach a warm instance.

## Endpoints

### `GET /`

Health check. No authentication required.

```json
{ "status": "ok", "try": "/images?class_name=pizza" }
```

### `GET /images`

Returns a page of images that contain at least one annotation of the requested class.

Requires the `x-api-key` header (see [Authentication](#authentication)).

| Parameter    | Type    | Default  | Description                                                                 |
| ------------ | ------- | -------- | --------------------------------------------------------------------------- |
| `class_name` | string  | required | Class to search for, e.g. `pizza`. Box filtering is case-insensitive.      |
| `limit`      | integer | `25`     | Results per page, from 1 to 100.                                            |
| `offset`     | integer | `0`      | Number of results to skip, for pagination.                                  |
| `all_boxes`  | boolean | `false`  | If `true`, include boxes for every class in each image, not just the requested one. |

Example request:

```bash
curl -H "x-api-key: $ACCESS_KEY" \
  "https://your-app.vercel.app/images?class_name=pizza&limit=2"
```

Example response:

```json
{
  "class": "pizza",
  "total": 184,
  "offset": 0,
  "limit": 2,
  "results": [
    {
      "id": "aB3dE5fG7hJ9kL1mN2pQ",
      "name": "scene_0412.jpg",
      "split": "train",
      "image_url": "https://source.roboflow.com/owner123/aB3dE5fG7hJ9kL1mN2pQ/original.jpg",
      "thumb_url": "https://source.roboflow.com/owner123/aB3dE5fG7hJ9kL1mN2pQ/thumb.jpg",
      "width": 1280,
      "height": 720,
      "class_counts": { "pizza": 2, "soda": 1 },
      "boxes": [
        { "label": "pizza", "x": 582, "y": 348, "width": 140, "height": 96 },
        { "label": "pizza", "x": 901, "y": 410, "width": 118, "height": 80 }
      ]
    }
  ]
}
```

The values above are illustrative.

#### Response fields

| Field          | Description                                                                         |
| -------------- | ----------------------------------------------------------------------------------- |
| `total`        | Total number of matching images, for pagination.                                    |
| `id`           | Roboflow image ID.                                                                  |
| `name`         | File name in Roboflow.                                                              |
| `split`        | Dataset split: `train`, `valid` or `test`.                                          |
| `image_url`    | Link to the full-size image hosted on Roboflow.                                     |
| `thumb_url`    | Link to a thumbnail, if Roboflow provides one.                                      |
| `width`, `height` | Image dimensions in pixels.                                                      |
| `class_counts` | Number of annotations of each class in the image.                                   |
| `boxes`        | Bounding boxes as `{label, x, y, width, height}` in pixels.                         |

> **Box coordinates:** Roboflow's annotation format typically gives `x` and `y` as the **center** of the box, not the top-left corner. Check one image against the Roboflow UI before drawing boxes. To convert to top-left: `left = x - width / 2`, `top = y - height / 2`.

### Pagination

Use `offset` and `limit` together, and stop when `offset` is greater than or equal to `total`:

```bash
/images?class_name=pizza&limit=25&offset=0
/images?class_name=pizza&limit=25&offset=25
/images?class_name=pizza&limit=25&offset=50
```

### Errors

| Status | Cause                                                                                         |
| ------ | --------------------------------------------------------------------------------------------- |
| `401`  | Missing or wrong `x-api-key` header, or `ACCESS_KEY` is not set on the server.                |
| `422`  | Invalid query parameters, e.g. `class_name` missing or `limit` above 100.                     |
| Other  | Errors from Roboflow are passed through with Roboflow's status code and message, e.g. a bad Roboflow key or a wrong workspace or project slug. |

FastAPI's interactive docs are available at `/docs`.

## Authentication

Callers must send the `ACCESS_KEY` value in an `x-api-key` header. The key is compared in constant time. If `ACCESS_KEY` is not set, every request to `/images` is rejected, so the API never runs unprotected by accident.

Your Roboflow API key stays on the server and is never returned to callers.

## Environment variables

| Variable             | Description                                                              |
| -------------------- | ------------------------------------------------------------------------ |
| `ROBOFLOW_API_KEY`   | Your Roboflow API key. A scoped key with `image:read` is enough.         |
| `ROBOFLOW_WORKSPACE` | Roboflow workspace slug.                                                 |
| `ROBOFLOW_PROJECT`   | Roboflow project slug.                                                   |
| `ACCESS_KEY`         | A secret you choose. Callers send it as the `x-api-key` header.          |

To generate a strong `ACCESS_KEY`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

## Running locally

Requires Python 3.9 or later.

```bash
pip install -r requirements.txt uvicorn

export ROBOFLOW_API_KEY=your-roboflow-key
export ROBOFLOW_WORKSPACE=your-workspace
export ROBOFLOW_PROJECT=your-project
export ACCESS_KEY=your-access-key

uvicorn main:app --reload
```

Then try:

```bash
curl -H "x-api-key: $ACCESS_KEY" "http://localhost:8000/images?class_name=pizza"
```

You can also run it with `vercel dev`, which uses the environment variables set in your Vercel project.

## Deploying to Vercel

The project needs only two files:

```
main.py
requirements.txt
```

`requirements.txt`:

```
fastapi
httpx
```

Pinning versions (e.g. `fastapi==0.115.6`) is recommended so a new release can't break a deployment unexpectedly.

1. Push the project to GitHub, GitLab or Bitbucket and import it at [vercel.com/new](https://vercel.com/new), or run `vercel` from the project folder.
2. In **Project → Settings → Environment Variables**, add the four variables listed above.
3. Redeploy so the new variables take effect, or run `vercel --prod`.

Vercel detects FastAPI automatically, so no `vercel.json` or build command is needed.

## Limitations and notes

- **Roboflow API usage:** each request makes one search call plus one details call per uncached image, so a page of 25 images can mean up to 26 Roboflow calls. Keep `limit` modest.
- **Timeouts:** Roboflow calls time out after 25 seconds, and each request must also finish within your Vercel plan's function duration limit.
- **Caching:** the in-memory cache does not survive between serverless instances. For a lasting cache, use Redis (e.g. Upstash) or add a `Cache-Control` header so Vercel's CDN caches responses.
- **Image links:** check that `image_url` loads in a private browser window. If it requires a Roboflow login, callers won't be able to open the links directly.
- **Browser clients:** to call the API from a web page on another domain, add FastAPI's `CORSMiddleware` with that domain. Note that any key sent from a browser is visible to its users.