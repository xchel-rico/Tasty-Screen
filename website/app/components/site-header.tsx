import { useEffect, useState } from "react";
import { Link } from "react-router";

const THEMES = [
  { name: "tasty", label: "Matinee" },
  { name: "tasty-night", label: "Late show" },
] as const;

type ThemeName = (typeof THEMES)[number]["name"];
const THEME_KEY = "tasty-theme";

function currentTheme(): ThemeName {
  if (typeof window === "undefined") return "tasty";
  const stored = window.localStorage.getItem(THEME_KEY);
  if (stored === "tasty" || stored === "tasty-night") return stored;
  return window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "tasty-night"
    : "tasty";
}

export function SiteHeader() {
  const [theme, setTheme] = useState<ThemeName>("tasty");

  useEffect(() => {
    const next = currentTheme();
    setTheme(next);
    document.documentElement.dataset.theme = next;
  }, []);

  function chooseTheme(next: ThemeName) {
    setTheme(next);
    window.localStorage.setItem(THEME_KEY, next);
    document.documentElement.dataset.theme = next;
  }

  return (
    <header className="navbar sticky top-0 z-40 border-b border-base-300/50 bg-base-100/80 px-4 backdrop-blur">
      <div className="navbar-start">
        <Link to="/" className="text-xl font-semibold tracking-tight">
          Tasty<span className="text-primary">Screen</span>
        </Link>
      </div>
      <div className="navbar-end">
        <nav className="flex items-center gap-4">
          <div className="hidden items-center gap-4 sm:flex">
            <Link
              to="/"
              className="text-sm text-base-content/70 hover:text-base-content"
            >
              Food categories
            </Link>
            <Link
              to="/movies"
              className="text-sm text-base-content/70 hover:text-base-content"
            >
              Movies
            </Link>
            <Link
              to="/research"
              className="text-sm text-base-content/70 hover:text-base-content"
            >
              Research
            </Link>
          </div>
          <details className="dropdown dropdown-end sm:hidden">
            <summary className="btn btn-ghost btn-sm" aria-label="Open menu">
              <svg
                xmlns="http://www.w3.org/2000/svg"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-5 w-5"
              >
                <line x1="4" x2="20" y1="6" y2="6" />
                <line x1="4" x2="20" y1="12" y2="12" />
                <line x1="4" x2="20" y1="18" y2="18" />
              </svg>
            </summary>
            <ul
              className="menu dropdown-content card mt-2 w-48 gap-1 bg-base-200 p-2 shadow-lg"
              onClick={(event) => {
                if ((event.target as HTMLElement).closest("a")) {
                  const details = event.currentTarget.closest("details");
                  if (details) details.open = false;
                }
              }}
            >
              <li>
                <Link to="/">Food categories</Link>
              </li>
              <li>
                <Link to="/movies">Movies</Link>
              </li>
              <li>
                <Link to="/research">Research</Link>
              </li>
            </ul>
          </details>
          <details className="dropdown dropdown-end">
            <summary className="btn btn-ghost btn-sm" aria-label="Change theme">
              <svg
                xmlns="http://www.w3.org/2000/svg"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-4 w-4"
              >
                <circle cx="13.5" cy="6.5" r=".5" fill="currentColor" />
                <circle cx="17.5" cy="10.5" r=".5" fill="currentColor" />
                <circle cx="8.5" cy="7.5" r=".5" fill="currentColor" />
                <circle cx="6.5" cy="12.5" r=".5" fill="currentColor" />
                <path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z" />
              </svg>
            </summary>
            <div className="dropdown-content card mt-2 w-44 bg-base-200 p-2 shadow-lg">
              {THEMES.map((option) => (
                <label
                  key={option.name}
                  className="flex cursor-pointer items-center gap-2 rounded-lg p-2 hover:bg-base-300"
                >
                  <input
                    type="radio"
                    name="tasty-theme"
                    checked={theme === option.name}
                    onChange={() => chooseTheme(option.name)}
                    className="radio radio-xs"
                  />
                  <span className="text-sm">{option.label}</span>
                </label>
              ))}
            </div>
          </details>
        </nav>
      </div>
    </header>
  );
}
