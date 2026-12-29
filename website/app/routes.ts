import { type RouteConfig, index, layout, route } from "@react-router/dev/routes";

export default [
  layout("routes/layout.tsx", [
    index("routes/home.tsx"),
    route("categories/:slug", "routes/categories.$slug.tsx"),
    route("movies", "routes/movies.tsx"),
    route("movies/:movie", "routes/movies.$movie.tsx"),
    route("research", "routes/research.tsx"),
  ]),
] satisfies RouteConfig;
