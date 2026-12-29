import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router";

import type { Route } from "./+types/home";
import { listFoodCategories } from "~/lib/food-categories.server";
import {
  fetchSiteIndex,
  fetchSiteMovies,
} from "~/lib/site-data.server";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "Food categories · Tasty Screen" },
    {
      name: "description",
      content: "Browse the food categories recognized by the visual detector.",
    },
  ];
}

export async function loader() {
  const [categories, siteIndex, siteMovies] = await Promise.all([
    listFoodCategories(),
    fetchSiteIndex(),
    fetchSiteMovies(),
  ]);

  const frames = (siteMovies?.movies ?? []).flatMap(
    (movie) => movie.frameList,
  );
  const dayOfYear = Math.floor(
    (Date.now() - new Date(new Date().getFullYear(), 0, 0).getTime()) /
      86_400_000,
  );
  const heroImage =
    frames.length > 0 ? frames[dayOfYear % frames.length].image : null;

  return { categories, siteIndex, siteMovies, heroImage };
}

export default function Home({ loaderData }: Route.ComponentProps) {
  const [query, setQuery] = useState("");
  const navigate = useNavigate();

  function surpriseMe() {
    const { categories } = loaderData;
    if (categories.length === 0) return;
    const pick = categories[Math.floor(Math.random() * categories.length)];
    navigate(`/categories/${pick.slug}`);
  }
  const normalizedQuery = query.trim().toLowerCase();
  const categories = useMemo(() => {
    if (!normalizedQuery) return loaderData.categories;
    return loaderData.categories.filter((category) => {
      const name = category.name.toLowerCase();
      const words = category.slug.replaceAll("_", " ");
      return name.includes(normalizedQuery) || words.includes(normalizedQuery);
    });
  }, [loaderData.categories, normalizedQuery]);

  return (
    <main className="mx-auto w-full max-w-6xl px-4 pb-8">
      <section className="relative -mx-4 mt-[-2rem] overflow-hidden px-4 py-16 sm:py-20">
        {loaderData.heroImage ? (
          <>
            <img
              src={loaderData.heroImage}
              alt=""
              className="absolute inset-0 h-full w-full object-cover"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-base-100 via-base-100/70 to-base-100/30" />
          </>
        ) : null}
        <div className="relative mx-auto max-w-3xl text-center">
          <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">
            Food, caught on camera.
          </h1>
          <p className="mx-auto mt-4 max-w-xl text-base-content/70">
            Explore the food our detector finds in movies — real frames,
            bounding boxes and confidence scores, linked to the scenes and
            films they come from.
          </p>
          <div className="mx-auto mt-6 flex w-full max-w-xl flex-col gap-3 sm:flex-row sm:items-center">
            <label className="input w-full">
              <span className="label">Search</span>
              <input
                type="search"
                placeholder="Pizza, soup, fruit"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
              />
            </label>
            {query ? (
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => setQuery("")}
              >
                Clear
              </button>
            ) : null}
            <button type="button" className="btn btn-primary" onClick={surpriseMe}>
              Surprise me
            </button>
          </div>
        </div>
      </section>

      {loaderData.siteIndex && loaderData.siteMovies ? (
        <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-4">
          {[
            [
              "Food categories",
              loaderData.siteIndex.categories.length.toLocaleString("en-US"),
            ],
            [
              "Frames analysed",
              loaderData.siteIndex.categories
                .reduce((sum, category) => sum + category.frames, 0)
                .toLocaleString("en-US"),
            ],
            [
              "Movies",
              loaderData.siteMovies.movies.length.toLocaleString("en-US"),
            ],
            [
              "Clips",
              loaderData.siteMovies.movies
                .reduce((sum, movie) => sum + movie.clips, 0)
                .toLocaleString("en-US"),
            ],
          ].map(([label, value]) => (
            <div key={label} className="card bg-base-200">
              <div className="card-body p-4">
                <p className="text-2xl font-semibold tabular-nums">{value}</p>
                <p className="text-sm text-base-content/70">{label}</p>
              </div>
            </div>
          ))}
        </div>
      ) : null}

      <div className="mt-10 flex flex-col gap-2">
        <h2 className="text-xl font-semibold">Browse food categories</h2>
        <p className="text-sm text-base-content/70">
          These are the categories the visual detector can recognize. Scene
          counts come from the latest pipeline run.
        </p>
      </div>

      <p className="mt-4 text-sm text-base-content/70">
        {categories.length} {categories.length === 1 ? "category" : "categories"}
      </p>

      {categories.length === 0 ? (
        <div role="status" className="alert mt-4">
          <span>No categories match “{query.trim()}”.</span>
        </div>
      ) : (
        <ul className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {categories.map((category) => (
            <li key={category.slug}>
              <Link
                to={`/categories/${category.slug}`}
                className="card group block h-full bg-base-200 transition-all hover:-translate-y-0.5 hover:shadow-lg focus-visible:outline-2 focus-visible:outline-offset-2"
              >
                <figure className="relative aspect-[4/3] overflow-hidden">
                  <img
                    src={category.image}
                    alt={category.name}
                    className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                  />
                </figure>
                <div className="card-body">
                  <h2 className="card-title">{category.name}</h2>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
