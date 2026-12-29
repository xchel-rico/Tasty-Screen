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
        <nav className="flex items-center gap-4">
          <Link to="/" className="text-sm text-base-content/70 hover:text-base-content">
            Food categories
          </Link>
          <Link to="/movies" className="text-sm text-base-content/70 hover:text-base-content">
            Movies
          </Link>
          <Link to="/research" className="text-sm text-base-content/70 hover:text-base-content">
            Research
          </Link>
        </nav>
      </div>
    </header>
  );
}
