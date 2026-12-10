import { Outlet } from "react-router";

import { SiteHeader } from "~/components/site-header";

export default function Layout() {
  return (
    <div className="min-h-screen bg-base-100 text-base-content">
      <SiteHeader />
      <Outlet />
    </div>
  );
}
