export const IMAGE_LIMIT = 12;

export type FoodCategory = {
  slug: string;
  name: string;
  image: string;
};

export type Detection = {
  label: string;
  confidence: number;
  x: number;
  y: number;
  width: number;
  height: number;
};

export type DetectedFrame = {
  id: string;
  image: string;
  detections: Detection[];
};

export type RoboflowBox = {
  label: string;
  x: number;
  y: number;
  width: number;
  height: number;
};

export type RoboflowImage = {
  id: string;
  name: string | null;
  split: string | null;
  imageUrl: string;
  thumbUrl: string | null;
  width: number | null;
  height: number | null;
  classCounts: Record<string, number>;
  boxes: RoboflowBox[];
};

export type RoboflowImagePage = {
  className: string;
  total: number | null;
  offset: number;
  limit: number;
  results: RoboflowImage[];
};

export function foodNameFromFile(filename: string) {
  const base = filename.replace(/\.[^.]+$/, "");
  return base
    .split("_")
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

export function formatConfidence(confidence: number) {
  return `${Math.round(confidence * 100)}%`;
}
