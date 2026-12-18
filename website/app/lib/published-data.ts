import type { Detection } from "./food-categories";

export type PublishedFrame = {
  id: string;
  image: string;
  width: number | null;
  height: number | null;
  movie: string;
  year: number | null;
  clipLink: string | null;
  timestampSec: number | null;
  detections: Detection[];
};

export type PublishedCategory = {
  slug: string;
  name: string;
  isBeverage: boolean;
  sample: boolean;
  updatedAt: string | null;
  frames: PublishedFrame[];
};
