import { useMemo, useState } from "react";
import { Link } from "react-router";

import type { Route } from "./+types/movies";
import { websiteSlugFor } from "~/lib/site-data";
import { fetchSiteMovies } from "~/lib/site-data.server";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "Movies · Tasty Screen" },
    {
      name: "description",
      content: "Search the movies where food appears on screen.",
    },
  ];
}

export async function loader() {
  return { siteMovies: await fetchSiteMovies() };
}

export default function MoviesPage({ loaderData }: Route.ComponentProps) {
  const [query, setQuery] = useState("");
  const movies = loaderData.siteMovies?.movies ?? [];

  const normalizedQuery = query.trim().toLowerCase();
  const visible = useMemo(() => {
    if (!normalizedQuery) return movies;
    return movies.filter((movie) =>
      movie.movie.toLowerCase().includes(normalizedQuery),
    );
  }, [movies, normalizedQuery]);

  return (
    <main className="mx-auto w-full max-w-6xl px-4 py-8">
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-semibold">Movies</h1>
        <p className="max-w-2xl text-base-content/70">
          Search the movies where the detector found food on screen. Open a
          movie to see every annotated frame.
        </p>
      </div>

      <label className="input mt-6 w-full max-w-xl">
        <span className="label">Search</span>
        <input
          type="search"
          placeholder="Movie title"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
      </label>

      {loaderData.siteMovies === null ? (
        <div role="status" className="alert mt-6">
          <span>Movie data is unavailable right now. Try again later.</span>
        </div>
      ) : visible.length === 0 ? (
        <div role="status" className="alert mt-6">
          <span>No movies match “{query.trim()}”.</span>
        </div>
      ) : (
        <>
          <p className="mt-4 text-sm text-base-content/70">
            {visible.length} {visible.length === 1 ? "movie" : "movies"}
          </p>
          <ul className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {visible.map((movie) => {
              const thumbnail = movie.frameList[0]?.image ?? null;
              return (
                <li key={movie.movie}>
                  <div className="card h-full bg-base-200 transition-shadow hover:shadow-md">
                    <Link
                      to={`/movies/${encodeURIComponent(movie.movie)}`}
                      className="block focus-visible:outline-2 focus-visible:outline-offset-2"
                    >
                      <figure className="relative aspect-video overflow-hidden">
                        {thumbnail ? (
                          <img
                            src={thumbnail}
                            alt={`${movie.movie} food scene`}
                            className="h-full w-full object-cover"
                            loading="lazy"
                          />
                        ) : (
                          <div className="flex h-full w-full items-center justify-center bg-base-300 text-sm text-base-content/50">
                            No preview
                          </div>
                        )}
                        <span className="badge badge-sm absolute bottom-2 right-2 bg-black/70 text-white">
                          {movie.frames}{" "}
                          {movie.frames === 1 ? "frame" : "frames"}
                        </span>
                      </figure>
                    </Link>
                    <div className="card-body">
                      <h2 className="card-title text-base">
                        <Link
                          to={`/movies/${encodeURIComponent(movie.movie)}`}
                          className="link link-hover"
                        >
                          {movie.movie}
                        </Link>
                        {movie.year !== null ? (
                          <span className="text-sm font-normal text-base-content/60">
                            ({movie.year})
                          </span>
                        ) : null}
                      </h2>
                      <div className="flex flex-wrap gap-1">
                        {movie.categories.slice(0, 4).map((category) => (
                          <Link
                            key={category.slug}
                            to={`/categories/${websiteSlugFor(category.slug)}`}
                            className="badge badge-ghost badge-sm"
                          >
                            {category.slug.replaceAll("-", " ")}
                          </Link>
                        ))}
                        {movie.categories.length > 4 ? (
                          <span className="badge badge-ghost badge-sm">
                            +{movie.categories.length - 4}
                          </span>
                        ) : null}
                      </div>
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </main>
  );
}
