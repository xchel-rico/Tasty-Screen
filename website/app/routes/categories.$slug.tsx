import { data, isRouteErrorResponse, Link } from "react-router";

import type { Route } from "./+types/categories.$slug";
import { MovieScenes } from "~/components/movie-scenes";
import { listFoodCategories } from "~/lib/food-categories.server";
import { listDatasetImages } from "~/lib/food-images.server";
import { publishedSlugFor } from "~/lib/site-data";
import { fetchSiteCategory, fetchSiteMovies } from "~/lib/site-data.server";

export function meta({ loaderData }: Route.MetaArgs) {
  const name = loaderData?.category.name ?? "Food category";
  return [
    { title: `${name} · Tasty Screen` },
    { name: "description", content: `Movie scenes featuring ${name}.` },
  ];
}

export async function loader({ params }: Route.LoaderArgs) {
  const categories = await listFoodCategories();
  const category = categories.find((item) => item.slug === params.slug);
  if (!category) throw data("Category not found", { status: 404 });
  const [siteCategory, examples, movies] = await Promise.all([
    fetchSiteCategory(publishedSlugFor(category.slug)),
    listDatasetImages(category.slug),
    fetchSiteMovies(),
  ]);
  return { category, siteCategory, examples, movies };
}

export default function CategoryPage({ loaderData }: Route.ComponentProps) {
  const { category, siteCategory, examples, movies } = loaderData;
  return (
    <main className="mx-auto w-full max-w-6xl px-4 py-8">
      <div className="breadcrumbs text-sm">
        <ul><li><Link to="/">Food categories</Link></li><li>{category.name}</li></ul>
      </div>
      <h1 className="mt-4 text-3xl font-semibold">{category.name}</h1>
      <p className="mt-2 max-w-2xl text-base-content/70">
        Explore movie frames featuring {category.name}.
      </p>
      <section className="mt-8">
        <h2 className="text-2xl font-semibold">Movie scenes</h2>
        <div className="mt-4">
          <MovieScenes key={category.slug} foodName={category.name} category={siteCategory} examples={examples} movies={movies} />
        </div>
      </section>
    </main>
  );
}

export function ErrorBoundary({ error }: Route.ErrorBoundaryProps) {
  const missing = isRouteErrorResponse(error) && error.status === 404;
  return (
    <main className="mx-auto w-full max-w-6xl px-4 py-8">
      <h1 className="text-3xl font-semibold">{missing ? "Category not found" : "Something went wrong"}</h1>
      <p className="mt-2 text-base-content/70">
        {missing ? "That food category is not part of the detector." : "The category could not be loaded."}
      </p>
      <Link to="/" className="btn mt-6">Back to categories</Link>
    </main>
  );
}
