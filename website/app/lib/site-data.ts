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
