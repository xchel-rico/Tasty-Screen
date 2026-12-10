"""
Movie food annotations API, backed by Roboflow-hosted images. Deploys to Vercel as-is.

Environment variables (set in Vercel → Project → Settings → Environment Variables):
    ROBOFLOW_API_KEY      your Roboflow key (never expose to clients)
    ROBOFLOW_WORKSPACE    workspace slug
    ROBOFLOW_PROJECT      project slug
    ACCESS_KEY            a secret you choose; callers send it as the x-api-key header

Example call:
    curl -H "x-api-key: $ACCESS_KEY" "https://your-app.vercel.app/images?class_name=pizza"
"""
import asyncio
import os
import secrets

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Query

API_KEY = os.environ.get("ROBOFLOW_API_KEY", "")
WORKSPACE = os.environ.get("ROBOFLOW_WORKSPACE", "")
PROJECT = os.environ.get("ROBOFLOW_PROJECT", "")
ACCESS_KEY = os.environ.get("ACCESS_KEY", "")
BASE = f"https://api.roboflow.com/{WORKSPACE}/{PROJECT}"

app = FastAPI(title="Movie Food Annotations API")

# Per-instance cache: serverless instances are short-lived, so this only helps
# with repeat requests that land on a warm instance.
DETAIL_CACHE: dict[str, dict] = {}


def require_key(x_api_key: str = Header(default="")):
    if not ACCESS_KEY or not secrets.compare_digest(x_api_key, ACCESS_KEY):
        raise HTTPException(401, "Missing or invalid x-api-key header")


async def search(client, class_name: str, offset: int, limit: int) -> dict:
    r = await client.post(f"{BASE}/search", json={
        "class_name": class_name,
        "in_dataset": True,
        "offset": offset,
        "limit": limit,
        "fields": ["id", "name", "url", "split", "annotations"],
    })
    r.raise_for_status()
    return r.json()


async def image_details(client, sem, image_id: str) -> dict:
    if image_id in DETAIL_CACHE:
        return DETAIL_CACHE[image_id]
    async with sem:
        r = await client.get(f"{BASE}/images/{image_id}")
    r.raise_for_status()
    DETAIL_CACHE[image_id] = r.json()["image"]
    return DETAIL_CACHE[image_id]


@app.get("/")
def health():
    return {"status": "ok", "try": "/images?class_name=pizza"}


@app.get("/images", dependencies=[Depends(require_key)])
async def images_for_class(
    class_name: str = Query(..., description="e.g. pizza"),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    all_boxes: bool = Query(False, description="Include boxes of other classes too"),
):
    sem = asyncio.Semaphore(8)  # limit parallel calls to Roboflow
    # Client is created per request: a global async client can break when the
    # serverless runtime reuses an instance with a new event loop.
    async with httpx.AsyncClient(timeout=25, params={"api_key": API_KEY}) as client:
        try:
            found = await search(client, class_name, offset, limit)
            details = await asyncio.gather(
                *(image_details(client, sem, row["id"]) for row in found["results"])
            )
        except httpx.HTTPStatusError as e:
            raise HTTPException(e.response.status_code, e.response.text)

    results = []
    for row, d in zip(found["results"], details):
        ann = d.get("annotation") or {}
        boxes = ann.get("boxes", [])
        if not all_boxes:
            boxes = [b for b in boxes if b["label"].lower() == class_name.lower()]
        results.append({
            "id": row["id"],
            "name": row.get("name"),
            "split": row.get("split"),
            "image_url": row.get("url") or d.get("urls", {}).get("original"),
            "thumb_url": d.get("urls", {}).get("thumb"),
            "width": ann.get("width"),
            "height": ann.get("height"),
            "class_counts": row.get("annotations", {}).get("classes"),
            "boxes": boxes,  # [{label, x, y, width, height}] in pixels
        })

    return {"class": class_name, "total": found.get("total"),
            "offset": offset, "limit": limit, "results": results}