import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router";

import type { Route } from "./+types/home";
import { listFoodCategories } from "~/lib/food-categories.server";
import { fetchSiteIndex, fetchSiteMovies } from "~/lib/site-data.server";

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
  return { categories, siteIndex, siteMovies };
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
    <main className="mx-auto w-full max-w-6xl px-4 py-8">
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-semibold">Food categories</h1>
        <p className="max-w-2xl text-base-content/70">
          These are the categories the visual detector can recognize. Open a
          category to see the frames where it was found, with each bounding box
          and confidence score.
        </p>
      </div>

      <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-center">
        <label className="input w-full max-w-xl">
          <span className="label">Search</span>
          <input
            type="search"
            placeholder="Pizza, soup, fruit"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </label>
        {query ? (
          <button type="button" className="btn btn-ghost" onClick={() => setQuery("")}>
            Clear
          </button>
        ) : null}
        <button type="button" className="btn" onClick={surpriseMe}>
          Surprise me
        </button>
      </div>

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
                className="card h-full bg-base-200 transition-shadow hover:shadow-md focus-visible:outline-2 focus-visible:outline-offset-2"
              >
                <figure className="aspect-[4/3] overflow-hidden">
                  <img
                    src={category.image}
                    alt={category.name}
                    className="h-full w-full object-cover"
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
