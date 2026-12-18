import { readFile } from "node:fs/promises";
import path from "node:path";

import type { Detection } from "./food-categories";
import { parseDetection } from "./food-categories.server";
import type { PublishedCategory, PublishedFrame } from "./published-data";

const DATA_URL = process.env.WEBSITE_DATA_URL?.replace(/\/+$/, "");
const DATA_DIR =
  process.env.WEBSITE_DATA_DIR ??
  path.join(process.cwd(), "..", "examples", "website");
const SLUG_PATTERN = /^[a-z0-9-]+$/i;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function stringValue(value: unknown): string | null {
  return typeof value === "string" && value.trim() !== "" ? value : null;
}

function numberValue(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

async function fetchJson(url: string): Promise<unknown | null> {
  try {
    const response = await fetch(url, {
      signal: AbortSignal.timeout(15_000),
    });
    if (!response.ok) return null;
    return (await response.json()) as unknown;
  } catch {
    return null;
  }
}

async function readJson(file: string): Promise<unknown | null> {
  try {
    return JSON.parse(await readFile(file, "utf8")) as unknown;
  } catch {
    return null;
  }
}

async function loadJson(relativePath: string): Promise<unknown | null> {
  if (DATA_URL) return fetchJson(`${DATA_URL}/${relativePath}`);
  return readJson(path.join(DATA_DIR, relativePath));
}

function parseDetections(value: unknown): Detection[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((entry) => {
    const detection = parseDetection(entry);
    return detection ? [detection] : [];
  });
}

function parseFrame(value: unknown): PublishedFrame | null {
  if (!isRecord(value)) return null;
  const id = stringValue(value.id);
  const image = stringValue(value.image);
  const movie = stringValue(value.movie);
  if (!id || !image || !movie) return null;

  return {
    id,
    image,
    width: numberValue(value.width),
    height: numberValue(value.height),
    movie,
    year: numberValue(value.year),
    clipLink: stringValue(value.clip_link),
    timestampSec: numberValue(value.timestamp_sec),
    detections: parseDetections(value.detections),
  };
}

export async function loadPublishedCategory(
  slug: string,
): Promise<PublishedCategory | null> {
  if (!SLUG_PATTERN.test(slug)) return null;

  const raw = await loadJson(`categories/${slug}.json`);
  if (!isRecord(raw) || !Array.isArray(raw.frames)) return null;

  const frames = raw.frames.flatMap((frame) => {
    const parsed = parseFrame(frame);
    return parsed ? [parsed] : [];
  });

  return {
    slug: stringValue(raw.slug) ?? slug,
    name: stringValue(raw.name) ?? slug,
    isBeverage: raw.is_beverage === true,
    sample: raw.sample === true,
    updatedAt: stringValue(raw.updated_at),
    frames,
  };
}
