export type SiteIndexCategory = {
  slug: string;
  name: string;
  isBeverage: boolean;
  frames: number;
  movies: number;
};

export type SiteIndex = {
  sample: boolean;
  updatedAt: string | null;
  modelVersion: string | null;
  categories: SiteIndexCategory[];
};

export type SiteMovie = {
  movie: string;
  year: number | null;
  frames: number;
  clips: number;
  categories: { slug: string; frames: number }[];
};

export type SiteMovies = {
  sample: boolean;
  updatedAt: string | null;
  movies: SiteMovie[];
};

export type SiteFrameDetection = {
  label: string;
  confidence: number;
  x: number;
  y: number;
  width: number;
  height: number;
};

export type SiteFrame = {
  id: string;
  image: string;
  width: number | null;
  height: number | null;
  movie: string;
  year: number | null;
  clipLink: string | null;
  youtubeLink: string | null;
  timestampSec: number | null;
  detections: SiteFrameDetection[];
};

export type SiteCategoryFrames = {
  slug: string;
  name: string;
  isBeverage: boolean;
  sample: boolean;
  updatedAt: string | null;
  frames: SiteFrame[];
};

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

export function websiteSlugFor(publishedSlug: string) {
  const entry = Object.entries(PUBLISHED_SLUG_BY_SLUG).find(
    ([, value]) => value === publishedSlug,
  );
  return entry?.[0] ?? publishedSlug.replaceAll("-", "_");
}

export type LiveQ1Row = { category: string; appearances: number };
export type LiveQ6Row = {
  movie: string;
  year: number | null;
  references: number;
  scenes: number;
  categories: number;
};
export type LiveQ7Row = { kind: string; appearances: number };

export type LiveResearch = {
  sample: boolean;
  updatedAt: string | null;
  modelVersion: string | null;
  stats: {
    categories: number;
    frames: number;
    movies: number;
    clips: number;
  };
  q1: LiveQ1Row[];
  q6: LiveQ6Row[];
  q7: LiveQ7Row[];
};
