import type { Route } from "./+types/home";
import { Welcome } from "../welcome/welcome";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "Tasty Screen" },
    { name: "description", content: "Explore food through cinema" },
  ];
}

export default function Home() {
  return <Welcome />;
}
