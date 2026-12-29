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

export type SiteMovieFrame = {
  id: string;
  image: string;
  clipLink: string | null;
  youtubeLink: string | null;
  timestampSec: number | null;
  categories: string[];
};

export type SiteMovie = {
  movie: string;
  year: number | null;
  frames: number;
  clips: number;
  categories: { slug: string; frames: number }[];
  frameList: SiteMovieFrame[];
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

export type Q1Row = { category: string; appearances: number };
export type Q2Row = { food: string; mentions: number };
export type Q3Row = {
  movie: string;
  clip_title: string | null;
  category: string;
  foods_mentioned: string[];
};
export type Q4Row = {
  genre: string;
  scenes: number;
  references: number;
  refs_per_100_scenes: number;
};
export type Q5Row = { category: string; genres: string[] };
export type Q6Row = {
  movie: string;
  year: number | null;
  genre: string | null;
  references: number;
  foods: number;
  categories: number;
  scenes: number;
};
export type Q7Row = { kind: string; appearances: number };

export type ResearchAnswers = {
  q1: Q1Row[];
  q2: Q2Row[];
  q3: Q3Row[];
  q4: Q4Row[];
  q5: Q5Row[];
  q6: Q6Row[];
  q7: Q7Row[];
};

export const MIN_FRAME_CONFIDENCE = 0.4;

export type SiteStats = {
  sample: boolean;
  updatedAt: string | null;
  stats: Record<string, number>;
  answers: ResearchAnswers;
};
