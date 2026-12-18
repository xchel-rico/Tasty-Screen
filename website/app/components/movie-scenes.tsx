import { useMemo, useState } from "react";

import { formatConfidence } from "~/lib/food-categories";
import type { PublishedCategory, PublishedFrame } from "~/lib/published-data";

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

function topDetection(frame: PublishedFrame) {
  return frame.detections.reduce<PublishedFrame["detections"][number] | null>(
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
  category: PublishedCategory | null;
}) {
  const [decade, setDecade] = useState("all");
  const [order, setOrder] = useState<PublishedFrame[] | null>(null);

  const frames = category?.frames ?? [];
  const decades = useMemo(() => {
    const set = new Set(
      frames.map((frame) => decadeOf(frame.year)).filter(Boolean) as string[],
    );
    return [...set].sort().reverse();
  }, [frames]);

  const visible = useMemo(() => {
    const source = order ?? frames;
    if (decade === "all") return source;
    return source.filter((frame) => decadeOf(frame.year) === decade);
  }, [frames, order, decade]);

  function shuffle() {
    const next = [...frames];
    for (let i = next.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [next[i], next[j]] = [next[j], next[i]];
    }
    setOrder(next);
    setDecade("all");
  }

  if (!category || frames.length === 0) {
    return (
      <div role="status" className="alert mt-6">
        <span>
          No movie scenes are published for {foodName} yet. When the pipeline
          publishes them, each scene will show its movie, year and clip link.
        </span>
      </div>
    );
  }

  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <p className="text-sm text-base-content/70">
          {frames.length} {frames.length === 1 ? "scene" : "scenes"} from{" "}
          {new Set(frames.map((frame) => frame.movie)).size}{" "}
          {new Set(frames.map((frame) => frame.movie)).size === 1
            ? "movie"
            : "movies"}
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
                onChange={(event) => setDecade(event.target.value)}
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

      {visible.length === 0 ? (
        <div role="status" className="alert mt-6">
          <span>No scenes from the {decade}.</span>
        </div>
      ) : (
        <ul className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {visible.map((frame) => {
            const timestamp = formatTimestamp(frame.timestampSec);
            const best = topDetection(frame);
            const clipUrl = frame.clipLink
              ? frame.clipLink.includes("t=")
                ? frame.clipLink
                : `${frame.clipLink}${frame.clipLink.includes("?") ? "&" : "?"}t=${frame.timestampSec ?? 0}s`
              : null;

            return (
              <li key={frame.id} className="card bg-base-200">
                <a
                  href={clipUrl ?? undefined}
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
                      foodName,
                      timestamp ? `at ${timestamp}` : null,
                      best
                        ? `best detection ${formatConfidence(best.confidence)}`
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
      )}
    </div>
  );
}
