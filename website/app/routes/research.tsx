import { Link } from "react-router";

import type { Route } from "./+types/research";
import researchData from "~/data/research.json";
import { websiteSlugFor, type SiteStats } from "~/lib/site-data";
import { fetchSiteStats } from "~/lib/site-data.server";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "Research findings · Tasty Screen" },
    {
      name: "description",
      content: "Answers to seven business questions about food in movies.",
    },
  ];
}

type SampleJson = {
  generated_at: string;
  sample: boolean;
  stats: Record<string, number>;
  answers: SiteStats["answers"];
};

const sampleJson = researchData as unknown as SampleJson;

const sampleFallback: SiteStats = {
  sample: sampleJson.sample,
  updatedAt: sampleJson.generated_at,
  stats: sampleJson.stats,
  answers: sampleJson.answers,
};

export async function loader() {
  const siteStats = await fetchSiteStats();
  return { data: siteStats ?? sampleFallback, live: siteStats !== null };
}

function categoryLabel(value: string) {
  return value
    .replaceAll("-", " ")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function categoryRoute(value: string) {
  const slug = value.trim().toLowerCase().replace(/\s+/g, "-");
  return `/categories/${websiteSlugFor(slug)}`;
}

function formatCount(value: number) {
  return value.toLocaleString("en-US");
}

function BarList({
  rows,
  format = String,
}: {
  rows: { label: string; value: number; href?: string }[];
  format?: (value: number) => string;
}) {
  const max = Math.max(...rows.map((row) => row.value), 1);
  return (
    <ul className="mt-4 space-y-2">
      {rows.map((row) => (
        <li key={row.label} className="flex items-center gap-3">
          <span className="w-36 shrink-0 truncate text-sm sm:w-48">
            {row.href ? (
              <Link to={row.href} className="link link-hover">
                {row.label}
              </Link>
            ) : (
              row.label
            )}
          </span>
          <div className="h-4 min-w-0 flex-1 rounded bg-base-300">
            <div
              className="h-4 rounded bg-primary"
              style={{ width: `${(row.value / max) * 100}%` }}
            />
          </div>
          <span className="w-20 shrink-0 text-right text-sm tabular-nums text-base-content/70">
            {format(row.value)}
          </span>
        </li>
      ))}
    </ul>
  );
}

function QuestionCard({
  question,
  takeaway,
  source,
  children,
}: {
  question: string;
  takeaway: string;
  source: "live" | "sample";
  children: React.ReactNode;
}) {
  return (
    <section className="card mb-6 break-inside-avoid bg-base-200">
      <div className="card-body">
        <div className="flex items-start justify-between gap-2">
          <h2 className="card-title text-lg">{question}</h2>
          <span
            className={
              source === "live"
                ? "badge badge-sm badge-primary"
                : "badge badge-sm badge-ghost"
            }
          >
            {source === "live" ? "pipeline data" : "sample"}
          </span>
        </div>
        <p className="text-sm text-base-content/70">{takeaway}</p>
        {children}
      </div>
    </section>
  );
}

export default function ResearchPage({ loaderData }: Route.ComponentProps) {
  const { data, live } = loaderData;
  const { stats, answers } = data;

  const q1Top = answers.q1[0];
  const q2Top = answers.q2[0];
  const q4Top = answers.q4[0];
  const q5Top = answers.q5[0];
  const q6Top = answers.q6[0];

  const beverage =
    answers.q7.find((row) => row.kind === "beverage")?.appearances ?? 0;
  const solid =
    answers.q7.find((row) => row.kind === "solid food")?.appearances ?? 0;

  const statCards: [string, number | undefined][] = [
    ["Food categories", stats.food_categories],
    ["Scenes analysed", stats.scenes_analysed],
    ["Movies analysed", stats.movies_analysed],
    ["Frames analysed", stats.frames_analysed ?? stats.annotated_frames],
    ["Mentions found", stats.mentions_found],
    ["Scene descriptions", stats.described_found],
  ];

  const source = live ? "live" : "sample";

  return (
    <main className="mx-auto w-full max-w-6xl px-4 py-8">
      <h1 className="text-3xl font-semibold">Food in cinema: findings</h1>
      <p className="mt-2 max-w-2xl text-base-content/70">
        Answers to seven business questions about how food appears on screen and
        in dialogue across the movie clips we analyse.
      </p>

      {live ? (
        <div role="status" className="alert mt-6">
          <span>
            Answers come from the published pipeline stats
            {data.updatedAt
              ? `, updated ${new Date(data.updatedAt).toLocaleDateString()}`
              : ""}
            {data.sample ? " — still a sample run" : ""}.
          </span>
        </div>
      ) : (
        <div role="status" className="alert mt-6">
          <span>
            These answers are computed from the bundled sample dataset. Numbers
            will refresh once the pipeline stats are reachable.
          </span>
        </div>
      )}

      <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
        {statCards.map(([label, value]) => (
          <div key={label} className="card bg-base-200">
            <div className="card-body p-4">
              <p className="text-2xl font-semibold tabular-nums">
                {value === undefined ? "—" : formatCount(value)}
              </p>
              <p className="text-sm text-base-content/70">{label}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="mt-8 columns-1 gap-6 lg:columns-2">
        <QuestionCard
          question="Q1. Which food categories are shown on screen most often?"
          source={source}
          takeaway={`${q1Top ? categoryLabel(q1Top.category) : "—"} leads with ${q1Top?.appearances ?? 0} on-screen appearances.`}
        >
          <BarList
            rows={answers.q1.map((row) => ({
              label: categoryLabel(row.category),
              value: row.appearances,
              href: categoryRoute(row.category),
            }))}
          />
        </QuestionCard>

        <QuestionCard
          question="Q2. Which foods are mentioned most often in dialogue?"
          source={source}
          takeaway={`${q2Top?.food ?? "—"} is mentioned ${q2Top?.mentions ?? 0} times, more than any other food.`}
        >
          <BarList
            rows={answers.q2.map((row) => ({
              label: row.food,
              value: row.mentions,
            }))}
          />
        </QuestionCard>

        <QuestionCard
          question="Q3. In which scenes is the same food both mentioned and shown?"
          source={source}
          takeaway={
            answers.q3.length === 0
              ? "No scene has the same food category both mentioned and shown."
              : `${answers.q3.length} scene${answers.q3.length === 1 ? "" : "s"} feature${answers.q3.length === 1 ? "s" : ""} the same food category in dialogue and on screen.`
          }
        >
          {answers.q3.length === 0 ? null : (
            <div className="mt-4 overflow-x-auto">
              <table className="table">
                <thead>
                  <tr>
                    <th>Movie</th>
                    <th>Category</th>
                    <th>Foods mentioned</th>
                  </tr>
                </thead>
                <tbody>
                  {answers.q3.map((row, index) => (
                    <tr key={index}>
                      <td>
                        <span className="font-medium">{row.movie}</span>
                        {row.clip_title ? (
                          <span className="block max-w-56 truncate text-xs text-base-content/60">
                            {row.clip_title}
                          </span>
                        ) : null}
                      </td>
                      <td>
                        <Link
                          to={categoryRoute(row.category)}
                          className="link link-hover"
                        >
                          {categoryLabel(row.category)}
                        </Link>
                      </td>
                      <td>{row.foods_mentioned.join(", ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </QuestionCard>

        <QuestionCard
          question="Q4. Which genres have the highest food reference rate per 100 scenes?"
          source={source}
          takeaway={`${q4Top?.genre ?? "—"} leads with ${q4Top?.refs_per_100_scenes ?? 0} food references per 100 scenes.`}
        >
          <BarList
            rows={answers.q4.map((row) => ({
              label: row.genre,
              value: row.refs_per_100_scenes,
            }))}
            format={(value) => value.toFixed(1)}
          />
        </QuestionCard>

        <QuestionCard
          question="Q5. Which food categories appear across the widest range of genres?"
          source={source}
          takeaway={`${q5Top ? categoryLabel(q5Top.category) : "—"} appears in ${q5Top?.genres.length ?? 0} different genres.`}
        >
          <BarList
            rows={answers.q5.map((row) => ({
              label: categoryLabel(row.category),
              value: row.genres.length,
              href: categoryRoute(row.category),
            }))}
          />
        </QuestionCard>

        <QuestionCard
          question="Q6. Which movies feature the highest number of food references?"
          source={source}
          takeaway={`${q6Top?.movie ?? "—"} tops the list with ${q6Top?.references ?? 0} food references.`}
        >
          <BarList
            rows={answers.q6.map((row) => ({
              label: `${row.movie}${row.year ? ` (${row.year})` : ""}${row.genre ? ` · ${row.genre}` : ""}`,
              value: row.references,
            }))}
          />
        </QuestionCard>

        <QuestionCard
          question="Q7. Are beverages shown more often than solid food?"
          source={source}
          takeaway={
            beverage > solid
              ? `Yes — beverages appear ${beverage} times vs ${solid} for solid food.`
              : `No — solid food appears ${solid} times vs ${beverage} for beverages.`
          }
        >
          <BarList
            rows={[
              { label: "Solid food", value: solid },
              { label: "Beverages", value: beverage },
            ]}
          />
        </QuestionCard>
      </div>
    </main>
  );
}
