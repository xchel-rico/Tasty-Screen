import { useState } from "react";
import { data, isRouteErrorResponse, Link, useNavigate } from "react-router";

import type { Route } from "./+types/categories.$slug";
import { AnnotatedFrame } from "~/components/annotated-frame";
import { RoboflowImages } from "~/components/roboflow-images";
import { foodNameFromFile } from "~/lib/food-categories";
import {
  listDetectedFrames,
  listFoodCategories,
} from "~/lib/food-categories.server";
import { IMAGE_LIMIT, listRoboflowImages } from "~/lib/food-images.server";
import { loadPublishedCategory } from "~/lib/published-data.server";
import { MovieScenes } from "~/components/movie-scenes";

export function meta({ loaderData }: Route.MetaArgs) {
  const name = loaderData?.category.name ?? "Food category";
  return [
    { title: `${name} · Tasty Screen` },
    {
      name: "description",
      content: `Frames where the visual detector found ${name}.`,
    },
  ];
}

function requestedOffset(request: Request) {
  const raw = new URL(request.url).searchParams.get("offset");
  if (raw === null) return null;
  const parsed = Number.parseInt(raw, 10);
  return Number.isFinite(parsed) && parsed >= 0 ? parsed : null;
}

async function randomRoboflowPage(slug: string) {
  const probe = await listRoboflowImages(slug, 1, 0);
  const total = probe?.total ?? null;
  const offset =
    total !== null && total > IMAGE_LIMIT
      ? Math.floor(Math.random() * (total - IMAGE_LIMIT + 1))
      : 0;
  return listRoboflowImages(slug, IMAGE_LIMIT, offset);
}

export async function loader({ params, request }: Route.LoaderArgs) {
  const categories = await listFoodCategories();
  const category = categories.find((item) => item.slug === params.slug);
  if (!category) {
    throw data("Category not found", { status: 404 });
  }

  const offset = requestedOffset(request);
  const roboflowPromise =
    offset === null
      ? randomRoboflowPage(category.slug)
      : listRoboflowImages(category.slug, IMAGE_LIMIT, offset);

  const [frames, roboflowPage, scenes] = await Promise.all([
    listDetectedFrames(category.slug),
    roboflowPromise,
    loadPublishedCategory(category.slug.replaceAll("_", "-")),
  ]);

  return {
    category,
    frames,
    roboflowPage,
    scenes,
  };
}

export default function CategoryPage({ loaderData }: Route.ComponentProps) {
  const { category, frames, roboflowPage, scenes } = loaderData;
  const [tab, setTab] = useState<"scenes" | "detector">("scenes");
  const navigate = useNavigate();
  const images = roboflowPage?.results ?? [];
  const total = roboflowPage?.total ?? null;
  const canShuffle = total !== null && total > IMAGE_LIMIT;

  function shuffle() {
    if (!roboflowPage || total === null || total <= IMAGE_LIMIT) return;
    const maxOffset = total - IMAGE_LIMIT;
    let next = Math.floor(Math.random() * (maxOffset + 1));
    if (next === roboflowPage.offset && maxOffset > 0) {
      next = (next + 1) % (maxOffset + 1);
    }
    navigate(`?offset=${next}`);
  }

  return (
    <main className="mx-auto w-full max-w-6xl px-4 py-8">
      <div className="breadcrumbs text-sm">
        <ul>
          <li>
            <Link to="/">Food categories</Link>
          </li>
          <li>{category.name}</li>
        </ul>
      </div>

      <h1 className="mt-4 text-3xl font-semibold">{category.name}</h1>
      <p className="mt-2 max-w-2xl text-base-content/70">
        Annotated frames where the detector found {category.name}. Each box is
        a detection, labeled with the model class and its confidence score.
      </p>

      <div role="tablist" className="tabs tabs-box mt-8">
        <button
          type="button"
          role="tab"
          className={tab === "scenes" ? "tab tab-active" : "tab"}
          onClick={() => setTab("scenes")}
        >
          Movie scenes
        </button>
        <button
          type="button"
          role="tab"
          className={tab === "detector" ? "tab tab-active" : "tab"}
          onClick={() => setTab("detector")}
        >
          Detector
        </button>
      </div>

      {tab === "scenes" ? (
        <section className="mt-6">
          <MovieScenes foodName={category.name} category={scenes} />
        </section>
      ) : (
        <>
          <section className="mt-8">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <h2 className="text-2xl font-semibold">Roboflow examples</h2>
                <p className="mt-2 max-w-2xl text-base-content/70">
                  Dataset images that contain the {category.name} class.
                  Shuffle to discover different images.
                </p>
              </div>
              {canShuffle ? (
                <button type="button" className="btn" onClick={shuffle}>
                  Shuffle
                </button>
              ) : null}
            </div>
            {roboflowPage && total !== null ? (
              <p className="mt-3 text-sm text-base-content/70">
                Showing {roboflowPage.offset + 1}–
                {Math.min(roboflowPage.offset + images.length, total)} of{" "}
                {total} dataset images
              </p>
            ) : null}
            <RoboflowImages images={images} className={category.name} />
          </section>

          {frames.length === 0 ? (
            <div role="status" className="alert mt-6">
              <span>
                No annotated frames are available for {category.name} yet. When
                the detector publishes them, each frame will show its bounding
                boxes and confidence scores.
              </span>
            </div>
          ) : (
            <ul className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-2">
              {frames.map((frame) => (
                <li key={frame.id} className="card bg-base-200">
                  <div className="card-body">
                    <h2 className="card-title">
                      {foodNameFromFile(frame.id)}
                    </h2>
                    <AnnotatedFrame
                      image={frame.image}
                      alt={`${category.name} detection frame ${foodNameFromFile(frame.id)}`}
                      detections={frame.detections}
                    />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </main>
  );
}

export function ErrorBoundary({ error }: Route.ErrorBoundaryProps) {
  const missing = isRouteErrorResponse(error) && error.status === 404;

  return (
    <main className="mx-auto w-full max-w-6xl px-4 py-8">
      <h1 className="text-3xl font-semibold">
        {missing ? "Category not found" : "Something went wrong"}
      </h1>
      <p className="mt-2 text-base-content/70">
        {missing
          ? "That food category is not part of the detector."
          : "The category could not be loaded."}
      </p>
      <Link to="/" className="btn mt-6">
        Back to categories
      </Link>
    </main>
  );
}
