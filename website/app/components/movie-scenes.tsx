import { useMemo, useState } from "react";

import { formatConfidence } from "~/lib/food-categories";
import {
  MIN_FRAME_CONFIDENCE,
  type SiteCategoryFrames,
  type SiteFrame,
} from "~/lib/site-data";

const PAGE_SIZE = 24;
const MIN_CONFIDENCE = MIN_FRAME_CONFIDENCE;

function formatTimestamp(seconds: number | null) {
  if (seconds === null || seconds < 0) return null;
  const total = Math.floor(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  const pad = (value: number) => String(value).padStart(2, "0");
  return hours > 0
    ? `${hours}:${pad(minutes)}:${pad(secs)}`
    : `${minutes}:${pad(secs)}`;
}

function decadeOf(year: number | null) {
  return year === null ? null : `${Math.floor(year / 10) * 10}s`;
}

function topDetection(frame: SiteFrame) {
  return frame.detections.reduce<SiteFrame["detections"][number] | null>(
    (best, detection) =>
      best === null || detection.confidence > best.confidence ? detection : best,
    null,
  );
}

export function MovieScenes({
  foodName,
  category,
}: {
  foodName: string;
  category: SiteCategoryFrames | null;
}) {
  const [decade, setDecade] = useState("all");
  const [order, setOrder] = useState<SiteFrame[] | null>(null);
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);

  const frames = useMemo(
    () =>
      (category?.frames ?? []).filter((frame) =>
        frame.detections.some(
          (detection) => detection.confidence >= MIN_CONFIDENCE,
        ),
      ),
    [category],
  );
  const decades = useMemo(() => {
    const set = new Set(
      frames.map((frame) => decadeOf(frame.year)).filter(Boolean) as string[],
    );
    return [...set].sort().reverse();
  }, [frames]);

  const visible = useMemo(() => {
    const source = order ?? frames;
    const filtered =
      decade === "all"
        ? source
        : source.filter((frame) => decadeOf(frame.year) === decade);
    return filtered.slice(0, visibleCount);
  }, [frames, order, decade, visibleCount]);

  const totalVisible = useMemo(() => {
    const source = order ?? frames;
    return decade === "all"
      ? source.length
      : source.filter((frame) => decadeOf(frame.year) === decade).length;
  }, [frames, order, decade]);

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

  const movieCount = new Set(frames.map((frame) => frame.movie)).size;

  const decadeCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const frame of frames) {
      const decade = decadeOf(frame.year);
      if (decade) counts.set(decade, (counts.get(decade) ?? 0) + 1);
    }
    return counts;
  }, [frames]);
  const peakDecade = [...decadeCounts.entries()].sort((a, b) => b[1] - a[1])[0];

  const movieFrameCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const frame of frames) {
      counts.set(frame.movie, (counts.get(frame.movie) ?? 0) + 1);
    }
    return [...counts.entries()].sort((a, b) => b[1] - a[1]);
  }, [frames]);
  const topMovies = movieFrameCounts.slice(0, 3);

  const confidenceValues = frames.flatMap((frame) =>
    frame.detections.map((detection) => detection.confidence),
  );
  const avgConfidence = confidenceValues.length
    ? Math.round(
        (confidenceValues.reduce((sum, value) => sum + value, 0) /
          confidenceValues.length) *
          100,
      )
    : null;

  if (!category) {
    return (
      <div role="status" className="alert mt-6">
        <span>
          Movie scene data for {foodName} is unavailable right now. Try again
          later.
        </span>
      </div>
    );
  }

  if (frames.length === 0) {
    return (
      <div role="status" className="alert mt-6">
        <span>
          {(category?.frames.length ?? 0) === 0
            ? `No movie scenes are published for ${foodName} yet. When the pipeline publishes them, each scene will show its movie, year and clip link.`
            : `No ${foodName} scenes meet the ${Math.round(MIN_CONFIDENCE * 100)}% confidence threshold.`}
        </span>
      </div>
    );
  }

  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <p className="text-sm text-base-content/70">
          {frames.length} {frames.length === 1 ? "frame" : "frames"} from{" "}
          {movieCount} {movieCount === 1 ? "movie" : "movies"} ·{" "}
          {Math.round(MIN_CONFIDENCE * 100)}%+ confidence
          {category.updatedAt
            ? ` · updated ${new Date(category.updatedAt).toLocaleDateString()}`
            : ""}
        </p>
        <div className="flex items-center gap-2">
          {decades.length > 1 ? (
            <label className="select select-sm">
              <select
                aria-label="Filter by decade"
                value={decade}
                onChange={(event) => {
                  setDecade(event.target.value);
                  setVisibleCount(PAGE_SIZE);
                }}
              >
                <option value="all">All decades</option>
                {decades.map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </select>
            </label>
          ) : null}
          <button type="button" className="btn btn-sm" onClick={shuffle}>
            Shuffle
          </button>
        </div>
      </div>

      <dl className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-sm text-base-content/70">
        {peakDecade ? (
          <div className="flex gap-1">
            <dt className="font-medium text-base-content">Peak decade:</dt>
            <dd>{peakDecade[0]}</dd>
          </div>
        ) : null}
        {topMovies.length > 0 ? (
          <div className="flex gap-1">
            <dt className="font-medium text-base-content">Top movies:</dt>
            <dd>{topMovies.map(([movie, count]) => `${movie} (${count})`).join(", ")}</dd>
          </div>
        ) : null}
        {avgConfidence !== null ? (
          <div className="flex gap-1">
            <dt className="font-medium text-base-content">Avg confidence:</dt>
            <dd>{avgConfidence}%</dd>
          </div>
        ) : null}
      </dl>

      {visible.length === 0 ? (
        <div role="status" className="alert mt-6">
          <span>No scenes from the {decade}.</span>
        </div>
      ) : (
        <>
          <ul className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {visible.map((frame) => {
              const timestamp = formatTimestamp(frame.timestampSec);
              const best = topDetection(frame);

              return (
                <li key={frame.id} className="card bg-base-200">
                  <a
                    href={frame.youtubeLink ?? frame.clipLink ?? undefined}
                    target="_blank"
                    rel="noreferrer"
                    className="group relative block"
                    aria-label={`Watch ${frame.movie} clip`}
                  >
                    <figure className="relative aspect-video overflow-hidden">
                      <img
                        src={frame.image}
                        alt={`${foodName} scene from ${frame.movie}`}
                        className="h-full w-full object-cover transition-transform group-hover:scale-105"
                        loading="lazy"
                      />
                      {frame.detections
                        .filter(
                          (detection) => detection.confidence >= MIN_CONFIDENCE,
                        )
                        .map((detection, index) => (
                        <div
                          key={`${frame.id}-${index}`}
                          className="pointer-events-none absolute border-2 border-amber-400 bg-amber-400/15"
                          style={{
                            left: `${detection.x * 100}%`,
                            top: `${detection.y * 100}%`,
                            width: `${detection.width * 100}%`,
                            height: `${detection.height * 100}%`,
                          }}
                        />
                      ))}
                      <div className="absolute inset-0 flex flex-col justify-end gap-1 bg-gradient-to-t from-black/80 via-black/30 to-transparent p-3 opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100">
                        <p className="text-sm font-medium text-white">
                          Watch clip ↗
                          {timestamp ? ` · ${timestamp}` : ""}
                        </p>
                        {frame.detections.length > 0 ? (
                          <p className="text-xs text-white/80">
                            {frame.detections
                              .map(
                                (detection) =>
                                  `${detection.label} ${formatConfidence(detection.confidence)}`,
                              )
                              .join(" · ")}
                          </p>
                        ) : null}
                      </div>
                    </figure>
                  </a>
                  <div className="card-body">
                    <h3 className="card-title text-base">
                      {frame.movie}
                      {frame.year !== null ? ` (${frame.year})` : ""}
                    </h3>
                    <p className="text-sm text-base-content/70">
                      {[
                        timestamp ? `at ${timestamp}` : null,
                        best
                          ? `${formatConfidence(best.confidence)} confidence`
                          : null,
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </p>
                  </div>
                </li>
              );
            })}
          </ul>
          {visibleCount < totalVisible ? (
            <div className="mt-6 text-center">
              <button
                type="button"
                className="btn"
                onClick={() => setVisibleCount((count) => count + PAGE_SIZE)}
              >
                Show more ({totalVisible - visibleCount} left)
              </button>
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}
