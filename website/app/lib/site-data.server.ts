import type {
  LiveQ1Row,
  LiveQ6Row,
  LiveQ7Row,
  LiveResearch,
  SiteCategoryFrames,
  SiteFrame,
  SiteIndex,
  SiteMovies,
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
      return [
        {
          movie,
          year: typeof entry.year === "number" ? entry.year : null,
          frames: numberValue(entry.frames),
          clips: numberValue(entry.clips),
          categories,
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

const PUBLISHED_SLUG_BY_SLUG: Record<string, string> = {
  alcoholic: "alcoholic-drink",
  burger: "burger-sandwich",
  cake: "cake-dessert",
  fruit: "fruit",
  hot_dog: "hot-dog",
  hot_drink: "hot-drink",
  other_food: "other-food",
  pizza: "pizza",
  salad: "salad-vegetables",
  soft_drink: "soft-drink-bottle",
  soup: "soup",
};

export function publishedSlugFor(slug: string) {
  return PUBLISHED_SLUG_BY_SLUG[slug] ?? slug.replaceAll("_", "-");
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

export function buildLiveResearch(
  index: SiteIndex,
  movies: SiteMovies,
): LiveResearch {
  const q1: LiveQ1Row[] = [...index.categories]
    .sort((a, b) => b.frames - a.frames)
    .map((category) => ({
      category: category.slug,
      appearances: category.frames,
    }));

  const q6: LiveQ6Row[] = [...movies.movies]
    .sort((a, b) => b.frames - a.frames || a.movie.localeCompare(b.movie))
    .slice(0, 10)
    .map((movie) => ({
      movie: movie.movie,
      year: movie.year,
      references: movie.frames,
      scenes: movie.clips,
      categories: movie.categories.length,
    }));

  const beverageFrames = index.categories
    .filter((category) => category.isBeverage)
    .reduce((sum, category) => sum + category.frames, 0);
  const solidFrames = index.categories
    .filter((category) => !category.isBeverage)
    .reduce((sum, category) => sum + category.frames, 0);
  const q7: LiveQ7Row[] = [
    { kind: "solid food", appearances: solidFrames },
    { kind: "beverage", appearances: beverageFrames },
  ].sort((a, b) => b.appearances - a.appearances);

  return {
    sample: index.sample || movies.sample,
    updatedAt: index.updatedAt ?? movies.updatedAt,
    modelVersion: index.modelVersion,
    stats: {
      categories: index.categories.length,
      frames: index.categories.reduce((sum, c) => sum + c.frames, 0),
      movies: movies.movies.length,
      clips: movies.movies.reduce((sum, m) => sum + m.clips, 0),
    },
    q1,
    q6,
    q7,
  };
}
