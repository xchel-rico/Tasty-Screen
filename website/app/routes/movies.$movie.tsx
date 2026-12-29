import { Link } from "react-router";

import type { Route } from "./+types/movies.$movie";
import { formatConfidence } from "~/lib/food-categories";
import {
  MIN_FRAME_CONFIDENCE,
  websiteSlugFor,
  type SiteFrame,
} from "~/lib/site-data";
import { fetchSiteCategory, fetchSiteMovies } from "~/lib/site-data.server";

export function meta({ loaderData }: Route.MetaArgs) {
  const title = loaderData?.movie?.movie;
  return [
    { title: title ? `${title} · Tasty Screen` : "Movie · Tasty Screen" },
    {
      name: "description",
      content: title
        ? `Annotated food frames from ${title}.`
        : "Annotated food frames from a movie.",
    },
  ];
}

type MovieFrame = SiteFrame & { categories: string[] };

function formatTimestamp(seconds: number | null) {
  if (seconds === null || seconds < 0) return null;
  const total = Math.floor(seconds);
  const minutes = Math.floor((total % 3600) / 60);
  const secs = total % 60;
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${minutes}:${pad(secs)}`;
}

export async function loader({ params }: Route.LoaderArgs) {
  const siteMovies = await fetchSiteMovies();
  const wanted = decodeURIComponent(params.movie);
  const movie =
    siteMovies?.movies.find((entry) => entry.movie === wanted) ??
    siteMovies?.movies.find(
      (entry) => entry.movie.toLowerCase() === wanted.toLowerCase(),
    );
  if (!siteMovies || !movie) return { movie: null, frames: [] };

  const categories = await Promise.all(
    movie.categories.map((category) => fetchSiteCategory(category.slug)),
  );

  const merged = new Map<string, MovieFrame>();
  for (const category of categories) {
    if (!category) continue;
    for (const frame of category.frames) {
      if (frame.movie !== movie.movie) continue;
      const existing = merged.get(frame.id);
      if (!existing) {
        merged.set(frame.id, { ...frame, categories: [category.slug] });
        continue;
      }
      existing.categories.push(category.slug);
      const seen = new Set(
        existing.detections.map(
          (detection) =>
            `${detection.label}:${detection.x.toFixed(3)}:${detection.y.toFixed(3)}`,
        ),
      );
      for (const detection of frame.detections) {
        const key = `${detection.label}:${detection.x.toFixed(3)}:${detection.y.toFixed(3)}`;
        if (!seen.has(key)) {
          seen.add(key);
          existing.detections.push(detection);
        }
      }
    }
  }

  const frames = [...merged.values()]
    .filter((frame) =>
      frame.detections.some(
        (detection) => detection.confidence >= MIN_FRAME_CONFIDENCE,
      ),
    )
    .sort((a, b) => (b.timestampSec ?? 0) - (a.timestampSec ?? 0));

  return { movie, frames };
}

export default function MovieDetailPage({
  loaderData,
}: Route.ComponentProps) {
  const { movie, frames } = loaderData;

  if (!movie) {
    return (
      <main className="mx-auto w-full max-w-6xl px-4 py-8">
        <div role="status" className="alert">
          <span>Movie not found.</span>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto w-full max-w-6xl px-4 py-8">
      <p className="text-sm text-base-content/70">
        <Link to="/movies" className="link link-hover">
          ← All movies
        </Link>
      </p>
      <div className="mt-2 flex flex-col gap-2">
        <h1 className="text-3xl font-semibold">
          {movie.movie}
          {movie.year !== null ? ` (${movie.year})` : ""}
        </h1>
        <p className="text-sm text-base-content/70">
          {frames.length} {frames.length === 1 ? "frame" : "frames"} ·{" "}
          {movie.clips} {movie.clips === 1 ? "clip" : "clips"} ·{" "}
          {Math.round(MIN_FRAME_CONFIDENCE * 100)}%+ confidence
        </p>
        <div className="flex flex-wrap gap-1">
          {movie.categories.map((category) => (
            <Link
              key={category.slug}
              to={`/categories/${websiteSlugFor(category.slug)}`}
              className="badge badge-ghost badge-sm"
            >
              {category.slug.replaceAll("-", " ")} ({category.frames})
            </Link>
          ))}
        </div>
      </div>

      {frames.length === 0 ? (
        <div role="status" className="alert mt-6">
          <span>
            No annotated frames for {movie.movie} meet the{" "}
            {Math.round(MIN_FRAME_CONFIDENCE * 100)}% confidence threshold.
          </span>
        </div>
      ) : (
        <ul className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {frames.map((frame) => {
            const timestamp = formatTimestamp(frame.timestampSec);
            const best = frame.detections.reduce<MovieFrame["detections"][number] | null>(
              (top, detection) =>
                top === null || detection.confidence > top.confidence
                  ? detection
                  : top,
              null,
            );

            return (
              <li key={frame.id} className="card bg-base-200">
                <a
                  href={frame.youtubeLink ?? frame.clipLink ?? undefined}
                  target="_blank"
                  rel="noreferrer"
                  className="group relative block"
                  aria-label={`Watch ${movie.movie} clip`}
                >
                  <figure className="relative aspect-video overflow-hidden">
                    <img
                      src={frame.image}
                      alt={`${movie.movie} food scene`}
                      className="h-full w-full object-cover transition-transform group-hover:scale-105"
                      loading="lazy"
                    />
                    {frame.detections
                      .filter(
                        (detection) =>
                          detection.confidence >= MIN_FRAME_CONFIDENCE,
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
                  <div className="flex flex-wrap gap-1">
                    {frame.categories.map((slug) => (
                      <Link
                        key={slug}
                        to={`/categories/${websiteSlugFor(slug)}`}
                        className="badge badge-ghost badge-sm"
                      >
                        {slug.replaceAll("-", " ")}
                      </Link>
                    ))}
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </main>
  );
}
