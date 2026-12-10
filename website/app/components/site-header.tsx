import { Link } from "react-router";

export function SiteHeader() {
  return (
    <header className="navbar bg-base-200 px-4">
      <div className="navbar-start">
        <Link to="/" className="text-xl font-semibold">
          Tasty Screen
        </Link>
      </div>
      <div className="navbar-end">
        <span className="text-sm text-base-content/70">Food categories</span>
      </div>
    </header>
  );
}
