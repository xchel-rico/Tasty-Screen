import type {
  ResearchAnswers,
  SiteCategoryFrames,
  SiteFrame,
  SiteIndex,
  SiteMovies,
  SiteStats,
} from "./site-data";

const DEFAULT_DATA_URL =
  "https://pub-9f1f83446518451d99b0d10775bf3978.r2.dev";
const DATA_URL = (
  process.env.WEBSITE_DATA_URL ?? DEFAULT_DATA_URL
).replace(/\/+$/, "");

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function stringValue(value: unknown): string | null {
  return typeof value === "string" && value.trim() !== "" ? value : null;
}

function numberValue(value: unknown): number {
  return typeof value === "number" && Number.isFinite(value) ? value : 0;
}

async function fetchJson(path: string): Promise<unknown | null> {
  try {
    const response = await fetch(`${DATA_URL}/${path}`, {
      signal: AbortSignal.timeout(15_000),
    });
    if (!response.ok) return null;
    return (await response.json()) as unknown;
  } catch {
    return null;
  }
}

export async function fetchAnnotatedExamples(slug: string): Promise<unknown | null> {
  if (!/^[a-z0-9-]+$/.test(slug)) return null;
  return fetchJson(`dataset-examples/categories/${slug}.json`);
}

export function resolveDataUrl(url: string): string {
  return new URL(url, `${DATA_URL}/`).toString();
}

export async function fetchSiteIndex(): Promise<SiteIndex | null> {
  const raw = await fetchJson("index.json");
  if (!isRecord(raw) || !Array.isArray(raw.categories)) return null;

  return {
    sample: raw.sample === true,
    updatedAt: stringValue(raw.updated_at),
    modelVersion: stringValue(raw.model_version),
    categories: raw.categories.flatMap((entry) => {
      if (!isRecord(entry)) return [];
      const slug = stringValue(entry.slug);
      if (!slug) return [];
      return [
        {
          slug,
          name: stringValue(entry.name) ?? slug,
          isBeverage: entry.is_beverage === true,
          frames: numberValue(entry.frames),
          movies: numberValue(entry.movies),
        },
      ];
    }),
  };
}

export async function fetchSiteMovies(): Promise<SiteMovies | null> {
  const raw = await fetchJson("movies.json");
  if (!isRecord(raw) || !Array.isArray(raw.movies)) return null;

  return {
    sample: raw.sample === true,
    updatedAt: stringValue(raw.updated_at),
    movies: raw.movies.flatMap((entry) => {
      if (!isRecord(entry)) return [];
      const movie = stringValue(entry.movie);
      if (!movie) return [];
      const categories = Array.isArray(entry.categories)
        ? entry.categories.flatMap((item) => {
            if (!isRecord(item)) return [];
            const slug = stringValue(item.slug);
            return slug ? [{ slug, frames: numberValue(item.frames) }] : [];
          })
        : [];
      const frameList = Array.isArray(entry.frame_list)
        ? entry.frame_list.flatMap((item) => {
            if (!isRecord(item)) return [];
            const id = stringValue(item.id);
            const image = stringValue(item.image);
            if (!id || !image) return [];
            return [
              {
                id,
                image,
                clipLink: stringValue(item.clip_link),
                youtubeLink: stringValue(item.youtube_link),
                timestampSec: numberValue(item.timestamp_sec) || null,
                categories: Array.isArray(item.categories)
                  ? item.categories.flatMap((slug) => {
                      const value = stringValue(slug);
                      return value ? [value] : [];
                    })
                  : [],
              },
            ];
          })
        : [];
      return [
        {
          movie,
          year: typeof entry.year === "number" ? entry.year : null,
          frames: numberValue(entry.frames),
          clips: numberValue(entry.clips),
          categories,
          frameList,
        },
      ];
    }),
  };
}

function parseDetection(value: unknown) {
  if (!isRecord(value)) return null;
  const label = stringValue(value.label);
  if (!label) return null;
  return {
    label,
    confidence: numberValue(value.confidence),
    x: numberValue(value.x),
    y: numberValue(value.y),
    width: numberValue(value.width),
    height: numberValue(value.height),
  };
}

function parseFrame(value: unknown): SiteFrame | null {
  if (!isRecord(value)) return null;
  const id = stringValue(value.id);
  const image = stringValue(value.image);
  const movie = stringValue(value.movie);
  if (!id || !image || !movie) return null;

  return {
    id,
    image,
    width: typeof value.width === "number" ? value.width : null,
    height: typeof value.height === "number" ? value.height : null,
    movie,
    year: typeof value.year === "number" ? value.year : null,
    clipLink: stringValue(value.clip_link),
    youtubeLink: stringValue(value.youtube_link),
    timestampSec: numberValue(value.timestamp_sec) || null,
    detections: Array.isArray(value.detections)
      ? value.detections.flatMap((d) => {
          const parsed = parseDetection(d);
          return parsed ? [parsed] : [];
        })
      : [],
  };
}

export async function fetchSiteCategory(
  slug: string,
): Promise<SiteCategoryFrames | null> {
  if (!/^[a-z0-9-]+$/i.test(slug)) return null;
  const raw = await fetchJson(`categories/${slug}.json`);
  if (!isRecord(raw) || !Array.isArray(raw.frames)) return null;

  return {
    slug: stringValue(raw.slug) ?? slug,
    name: stringValue(raw.name) ?? slug,
    isBeverage: raw.is_beverage === true,
    sample: raw.sample === true,
    updatedAt: stringValue(raw.updated_at),
    frames: raw.frames.flatMap((frame) => {
      const parsed = parseFrame(frame);
      return parsed ? [parsed] : [];
    }),
  };
}

const ANSWER_KEYS = ["q1", "q2", "q3", "q4", "q5", "q6", "q7"] as const;

export async function fetchSiteStats(): Promise<SiteStats | null> {
  const raw = await fetchJson("stats.json");
  if (!isRecord(raw) || !isRecord(raw.stats) || !isRecord(raw.answers)) {
    return null;
  }
  const answers = raw.answers as Record<string, unknown>;
  if (!ANSWER_KEYS.every((key) => Array.isArray(answers[key]))) return null;

  return {
    sample: raw.sample === true,
    updatedAt: stringValue(raw.updated_at),
    stats: Object.fromEntries(
      Object.entries(raw.stats).flatMap(([key, value]) =>
        typeof value === "number" && Number.isFinite(value) ? [[key, value]] : [],
      ),
    ),
    answers: answers as unknown as ResearchAnswers,
  };
}
