import { readdir, readFile } from "node:fs/promises";
import path from "node:path";

import {
  foodNameFromFile,
  type DetectedFrame,
  type Detection,
  type FoodCategory,
} from "./food-categories";

const IMAGE_EXTENSIONS = new Set([".jpg", ".jpeg", ".png", ".webp", ".gif"]);
const SLUG_PATTERN = /^[a-z0-9_]+$/i;
const CATEGORY_FILES = [
  "alcoholic.jpeg",
  "burger.jpeg",
  "cake.jpg",
  "fruit.jpeg",
  "hot_dog.jpeg",
  "hot_drink.jpg",
  "other_food.jpg",
  "pizza.jpeg",
  "salad.jpeg",
  "soft_drink.jpeg",
  "soup.jpg",
];

function detectionsDirectory(slug: string) {
  return path.join(process.cwd(), "public", "food_detections", slug);
}

function isImageFile(filename: string) {
  return (
    !filename.startsWith(".") &&
    IMAGE_EXTENSIONS.has(path.extname(filename).toLowerCase())
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isUnitInterval(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= 1;
}

export function parseDetection(value: unknown): Detection | null {
  if (!isRecord(value)) return null;
  if (typeof value.label !== "string" || value.label.trim() === "") return null;
  if (!isUnitInterval(value.confidence)) return null;
  if (!isUnitInterval(value.x) || !isUnitInterval(value.y)) return null;
  if (
    typeof value.width !== "number" ||
    typeof value.height !== "number" ||
    !Number.isFinite(value.width) ||
    !Number.isFinite(value.height) ||
    value.width <= 0 ||
    value.height <= 0 ||
    value.x + value.width > 1 ||
    value.y + value.height > 1
  ) {
    return null;
  }

  return {
    label: value.label.trim(),
    confidence: value.confidence,
    x: value.x,
    y: value.y,
    width: value.width,
    height: value.height,
  };
}

function parseDetections(payload: unknown): Detection[] {
  const entries = Array.isArray(payload)
    ? payload
    : isRecord(payload) && Array.isArray(payload.detections)
      ? payload.detections
      : [];

  return entries.flatMap((entry) => {
    const detection = parseDetection(entry);
    return detection ? [detection] : [];
  });
}

export async function listFoodCategories(): Promise<FoodCategory[]> {
  return CATEGORY_FILES.map((filename) => {
    const slug = filename.replace(/\.[^.]+$/, "");
    return {
      slug,
      name: foodNameFromFile(filename),
      image: `/food_images/${encodeURIComponent(filename)}`,
    };
  }).sort((a, b) => a.name.localeCompare(b.name));
}

export async function listDetectedFrames(slug: string): Promise<DetectedFrame[]> {
  if (!SLUG_PATTERN.test(slug)) return [];

  let files: string[];
  try {
    files = await readdir(detectionsDirectory(slug));
  } catch (error) {
    if (isRecord(error) && error.code === "ENOENT") return [];
    throw error;
  }

  const frames = await Promise.all(
    files.filter(isImageFile).sort((a, b) => a.localeCompare(b)).map(async (filename) => {
      const id = filename.replace(/\.[^.]+$/, "");
      const sidecar = path.join(
        detectionsDirectory(slug),
        `${id}.json`,
      );
      let detections: Detection[] = [];

      try {
        const payload = JSON.parse(await readFile(sidecar, "utf8")) as unknown;
        detections = parseDetections(payload);
      } catch (error) {
        if (!(isRecord(error) && error.code === "ENOENT")) {
          detections = [];
        }
      }

      return {
        id,
        image: `/food_detections/${encodeURIComponent(slug)}/${encodeURIComponent(filename)}`,
        detections,
      };
    }),
  );

  return frames;
}
