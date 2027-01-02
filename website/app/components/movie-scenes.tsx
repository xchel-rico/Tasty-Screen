import { useMemo, useState } from "react";

import { formatConfidence, type RoboflowImage } from "~/lib/food-categories";
import type { SiteCategoryFrames, SiteFrame, SiteMovies } from "~/lib/site-data";

const PAGE_SIZE = 24;
type GalleryDetection = Omit<SiteFrame["detections"][number], "confidence"> & { confidence: number | null };
type GalleryFrame = Omit<SiteFrame, "detections"> & {
  source: "prediction" | "annotation";
  detections: GalleryDetection[];
};

function formatTimestamp(seconds: number | null) {
  if (seconds === null || seconds < 0) return null;
  const total = Math.floor(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  const pad = (value: number) => String(value).padStart(2, "0");
  return hours > 0 ? `${hours}:${pad(minutes)}:${pad(secs)}` : `${minutes}:${pad(secs)}`;
}

function decadeOf(year: number | null) {
  return year === null ? null : `${Math.floor(year / 10) * 10}s`;
}

function videoId(link: string | null) {
  if (!link) return null;
  try {
    const url = new URL(link);
    if (url.hostname === "youtu.be") return url.pathname.slice(1);
    if (url.hostname === "youtube.com" || url.hostname.endsWith(".youtube.com")) return url.searchParams.get("v");
  } catch { /* Missing or malformed source URL. */ }
  return null;
}

function datasetFrames(examples: RoboflowImage[], movies: SiteMovies | null): GalleryFrame[] {
  const known = new Map<string, { movie: string; year: number | null }>();
  for (const movie of movies?.movies ?? []) {
    for (const frame of movie.frameList) {
      const id = videoId(frame.clipLink);
      if (id) known.set(id, { movie: movie.movie, year: movie.year });
    }
  }
  return examples.flatMap((image) => {
    if (!image.width || !image.height) return [];
    const width = image.width;
    const height = image.height;
    const match = image.name?.match(/^([A-Za-z0-9_-]{11})_(\d+)_jpg\.rf\./);
    const seconds = match ? Number(match[2]) : null;
    const source = match ? known.get(match[1]) : null;
    const link = match ? `https://www.youtube.com/watch?v=${match[1]}` : null;
    return [{
      id: `annotation-${image.id}`, image: image.imageUrl, width, height,
      movie: source?.movie ?? "Movie clip", year: source?.year ?? null,
      clipLink: link, timestampSec: seconds,
      youtubeLink: link && seconds !== null ? `${link}&t=${seconds}s` : link,
      source: "annotation" as const,
      detections: image.boxes.map((box) => ({
        label: box.label, confidence: null,
        x: (box.x - box.width / 2) / width, y: (box.y - box.height / 2) / height,
        width: box.width / width, height: box.height / height,
      })),
    }];
  });
}

export function MovieScenes({ foodName, category, examples, movies }: {
  foodName: string;
  category: SiteCategoryFrames | null;
  examples: RoboflowImage[];
  movies: SiteMovies | null;
}) {
  const [decade, setDecade] = useState("all");
  const [order, setOrder] = useState<GalleryFrame[] | null>(null);
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);
  const frames = useMemo<GalleryFrame[]>(() => {
    const predictions: GalleryFrame[] = (category?.frames ?? []).map((frame) => ({ ...frame, source: "prediction" as const }));
    const annotations = datasetFrames(examples, movies);
    const combined: GalleryFrame[] = [];
    for (let i = 0; i < Math.max(predictions.length, annotations.length); i++) {
      if (predictions[i]) combined.push(predictions[i]);
      if (annotations[i]) combined.push(annotations[i]);
    }
    return combined;
  }, [category, examples, movies]);
  const decades = useMemo(() => [...new Set(frames.map((frame) => decadeOf(frame.year)).filter((v): v is string => v !== null))].sort().reverse(), [frames]);
  const filtered = (order ?? frames).filter((frame) => decade === "all" || decadeOf(frame.year) === decade);
  const visible = filtered.slice(0, visibleCount);

  function shuffle() {
    const next = [...frames];
    for (let i = next.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [next[i], next[j]] = [next[j], next[i]];
    }
    setOrder(next);
    setDecade("all");
    setVisibleCount(PAGE_SIZE);
  }

  if (!category && examples.length === 0) return <div role="status" className="alert mt-6">Movie scene data for {foodName} is unavailable right now.</div>;
  if (frames.length === 0) return <div role="status" className="alert mt-6">No movie scenes are published for {foodName} yet.</div>;

  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <p className="text-sm text-base-content/70">{frames.length} {frames.length === 1 ? "frame" : "frames"}</p>
        <div className="flex items-center gap-2">
          {decades.length > 1 ? (
            <label className="select select-sm">
              <select aria-label="Filter by decade" value={decade} onChange={(event) => { setDecade(event.target.value); setVisibleCount(PAGE_SIZE); }}>
                <option value="all">All decades</option>
                {decades.map((value) => <option key={value} value={value}>{value}</option>)}
              </select>
            </label>
          ) : null}
          <button type="button" className="btn btn-sm" onClick={shuffle}>Shuffle</button>
        </div>
      </div>
      {visible.length === 0 ? <div role="status" className="alert mt-6">No scenes from the {decade}.</div> : (
        <>
          <ul className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {visible.map((frame) => {
              const timestamp = formatTimestamp(frame.timestampSec);
              const best = frame.detections.reduce<number | null>((value, box) => box.confidence !== null && (value === null || box.confidence > value) ? box.confidence : value, null);
              return (
                <li key={frame.id} className="card bg-base-200">
                  <a href={frame.youtubeLink ?? frame.clipLink ?? frame.image} target="_blank" rel="noreferrer" className="group relative block" aria-label={`View ${frame.movie}`}>
                    <figure className="relative overflow-hidden" style={{ aspectRatio: frame.width && frame.height ? `${frame.width} / ${frame.height}` : "16 / 9" }}>
                      <img src={frame.image} alt={`${foodName} scene from ${frame.movie}`} className="h-full w-full object-contain" loading="lazy" />
                      {frame.detections.map((detection, index) => (
                        <div key={`${frame.id}-${index}`} className="pointer-events-none absolute border-2 border-amber-400 bg-amber-400/15" style={{ left: `${detection.x * 100}%`, top: `${detection.y * 100}%`, width: `${detection.width * 100}%`, height: `${detection.height * 100}%` }} />
                      ))}
                      <div className="absolute inset-0 flex flex-col justify-end gap-1 bg-gradient-to-t from-black/80 via-black/30 to-transparent p-3 opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100">
                        <p className="text-sm font-medium text-white">{frame.clipLink ? "Watch clip ↗" : "View image ↗"}{timestamp ? ` · ${timestamp}` : ""}</p>
                        <p className="text-xs text-white/80">{frame.detections.map((detection) => detection.confidence === null ? detection.label : `${detection.label} ${formatConfidence(detection.confidence)}`).join(" · ")}</p>
                      </div>
                    </figure>
                  </a>
                  <div className="card-body">
                    <h3 className="card-title text-base">{frame.movie}{frame.year !== null ? ` (${frame.year})` : ""}</h3>
                    <p className="text-sm text-base-content/70">
                      {[timestamp ? `at ${timestamp}` : null, frame.source === "annotation" ? "Annotated" : best !== null ? `${formatConfidence(best)} confidence` : null].filter(Boolean).join(" · ")}
                    </p>
                  </div>
                </li>
              );
            })}
          </ul>
          {visibleCount < filtered.length ? <div className="mt-6 text-center"><button type="button" className="btn" onClick={() => setVisibleCount((count) => count + PAGE_SIZE)}>Show more ({filtered.length - visibleCount} left)</button></div> : null}
        </>
      )}
    </div>
  );
}
