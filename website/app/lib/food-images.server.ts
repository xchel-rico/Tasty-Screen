import {
  IMAGE_LIMIT,
  type RoboflowBox,
  type RoboflowImage,
  type RoboflowImagePage,
} from "./food-categories";
import { fetchAnnotatedExamples, resolveDataUrl } from "./site-data.server";

const API_URL = process.env.ROBOFLOW_IMAGES_API_URL;
const API_KEY = process.env.ROBOFLOW_IMAGES_API_KEY;

const ROBOFLOW_CLASS_BY_SLUG: Record<string, string> = {
  alcoholic: "alcoholic drink",
  burger: "burger-sandwich",
  cake: "cake-dessert",
  fruit: "fruit",
  hot_dog: "hot dog",
  hot_drink: "hot drink",
  other_food: "other food",
  pizza: "pizza",
  salad: "salad-vegetables",
  soft_drink: "soft drink-bottle",
  soup: "soup",
};

function roboflowClassName(slug: string) {
  return ROBOFLOW_CLASS_BY_SLUG[slug] ?? slug.replaceAll("_", " ");
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function finiteNumber(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function stringValue(value: unknown): string | null {
  return typeof value === "string" && value.trim() !== "" ? value : null;
}

function parseBox(value: unknown): RoboflowBox | null {
  if (!isRecord(value)) return null;
  const label = stringValue(value.label);
  const x = finiteNumber(value.x);
  const y = finiteNumber(value.y);
  const width = finiteNumber(value.width);
  const height = finiteNumber(value.height);

  if (!label || x === null || y === null || width === null || height === null) {
    return null;
  }

  return { label, x, y, width, height };
}

function parseImage(value: unknown): RoboflowImage | null {
  if (!isRecord(value)) return null;
  const id = stringValue(value.id);
  const imageUrl = stringValue(value.image_url);
  if (!id || !imageUrl) return null;

  const classCounts = isRecord(value.class_counts)
    ? Object.fromEntries(
        Object.entries(value.class_counts).flatMap(([key, count]) => {
          const parsedCount = finiteNumber(count);
          return parsedCount === null ? [] : [[key, parsedCount]];
        }),
      )
    : {};

  const boxes = Array.isArray(value.boxes)
    ? value.boxes.flatMap((box) => {
        const parsedBox = parseBox(box);
        return parsedBox ? [parsedBox] : [];
      })
    : [];

  return {
    id,
    name: stringValue(value.name),
    split: stringValue(value.split),
    imageUrl,
    thumbUrl: stringValue(value.thumb_url),
    width: finiteNumber(value.width),
    height: finiteNumber(value.height),
    classCounts,
    boxes,
  };
}

function parsePage(value: unknown): RoboflowImagePage | null {
  if (!isRecord(value) || !Array.isArray(value.results)) return null;

  const results = value.results.flatMap((result) => {
    const image = parseImage(result);
    return image ? [image] : [];
  });

  return {
    className: stringValue(value.class) ?? "",
    total: finiteNumber(value.total),
    offset: finiteNumber(value.offset) ?? 0,
    limit: finiteNumber(value.limit) ?? IMAGE_LIMIT,
    results,
  };
}

/** Load every dataset example for the combined scene gallery. */
export async function listDatasetImages(slug: string): Promise<RoboflowImage[]> {
  const className = roboflowClassName(slug);
  const page = parsePage(await fetchAnnotatedExamples(className.replaceAll(" ", "-")));
  return (page?.results ?? []).map((image) => ({
    ...image,
    imageUrl: resolveDataUrl(image.imageUrl),
  }));
}

export function isRoboflowConfigured() {
  return Boolean(API_URL && API_KEY);
}

export async function listRoboflowImages(
  slug: string,
  limit = IMAGE_LIMIT,
  offset = 0,
): Promise<RoboflowImagePage | null> {
  if (!isRoboflowConfigured() || !API_URL || !API_KEY) return null;

  const className = roboflowClassName(slug);
  const url = new URL("/images", API_URL);
  url.searchParams.set("class_name", className);
  url.searchParams.set("limit", String(Math.min(Math.max(limit, 1), 100)));
  url.searchParams.set("offset", String(Math.max(offset, 0)));

  try {
    const response = await fetch(url, {
      headers: { "x-api-key": API_KEY },
      signal: AbortSignal.timeout(30_000),
    });
    if (!response.ok) return null;

    return parsePage(await response.json());
  } catch {
    return null;
  }
}
