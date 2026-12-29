import { Link, Outlet, useNavigation } from "react-router";

import type { Route } from "./+types/layout";
import { SiteHeader } from "~/components/site-header";
import { fetchSiteIndex } from "~/lib/site-data.server";

export async function loader() {
  return { siteIndex: await fetchSiteIndex() };
}

export default function Layout({ loaderData }: Route.ComponentProps) {
  const navigation = useNavigation();
  const loading = navigation.state === "loading";
  const index = loaderData.siteIndex;

  return (
    <div className="flex min-h-screen flex-col bg-base-100 text-base-content">
      {loading ? (
        <div className="fixed inset-x-0 top-0 z-50 h-1 overflow-hidden bg-base-300">
          <div className="nav-progress h-full w-1/4 bg-primary" />
        </div>
      ) : null}
      <SiteHeader />
      <div className="flex-1">
        <Outlet />
      </div>
      <footer className="footer footer-center mt-12 border-t border-base-300/50 bg-base-200 px-4 py-8 text-sm text-base-content/60">
        <div>
          <p>
            Tasty Screen — food, detected in cinema.
            {index?.updatedAt
              ? ` Data updated ${new Date(index.updatedAt).toLocaleDateString()}.`
              : ""}
            {index?.modelVersion ? ` Detector: ${index.modelVersion}.` : ""}
          </p>
          <nav className="mt-2 flex justify-center gap-4">
            <Link to="/" className="link link-hover">
              Categories
            </Link>
            <Link to="/movies" className="link link-hover">
              Movies
            </Link>
            <Link to="/research" className="link link-hover">
              Research
            </Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
