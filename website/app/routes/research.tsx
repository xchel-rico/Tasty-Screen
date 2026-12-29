import { Link } from "react-router";

import type { Route } from "./+types/research";
import researchData from "~/data/research.json";
import { websiteSlugFor } from "~/lib/site-data";
import {
  buildLiveResearch,
  fetchSiteIndex,
  fetchSiteMovies,
} from "~/lib/site-data.server";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "Research findings · Tasty Screen" },
    {
      name: "description",
      content: "Answers to seven business questions about food in movies.",
    },
  ];
}

type SampleData = {
  generated_at: string;
  sample: boolean;
  stats: Record<string, number>;
  answers: {
    q1: { category: string; appearances: number }[];
    q2: { food: string; mentions: number }[];
    q3: {
      movie: string;
      clip_title: string | null;
      category: string;
      foods_mentioned: string[];
    }[];
    q4: {
      genre: string;
      scenes: number;
      references: number;
      refs_per_100_scenes: number;
    }[];
    q5: { category: string; genres: string[] }[];
    q6: {
      movie: string;
      year: number;
      genre: string | null;
      references: number;
      foods: number;
      categories: number;
      scenes: number;
    }[];
    q7: { kind: string; appearances: number }[];
  };
};

const sample = researchData as unknown as SampleData;

export async function loader() {
  const [index, movies] = await Promise.all([
    fetchSiteIndex(),
    fetchSiteMovies(),
  ]);
  const live = index && movies ? buildLiveResearch(index, movies) : null;
  return { live, sample };
}

function categoryLabel(slug: string) {
  return slug
    .replaceAll("-", " ")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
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
    <section className="card bg-base-200">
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
  const { live, sample: sampleJson } = loaderData;
  const { stats, answers } = sampleJson;

  const q1Sample = answers.q1;
  const q2 = answers.q2;
  const q3 = answers.q3;
  const q4 = answers.q4;
  const q5 = answers.q5;
  const q6Sample = answers.q6;
  const q7Sample = answers.q7;

  const q1Rows = (live?.q1 ?? q1Sample).map((row) => ({
    label: categoryLabel(row.category),
    value: row.appearances,
    href: `/categories/${websiteSlugFor(row.category)}`,
  }));
  const q1Top = live?.q1[0] ?? q1Sample[0];

  const q6Rows = live
    ? live.q6.map((row) => ({
        label: `${row.movie}${row.year ? ` (${row.year})` : ""}`,
        value: row.references,
      }))
    : q6Sample.map((row) => ({
        label: `${row.movie} (${row.year})`,
        value: row.references,
      }));
  const q6Top = live?.q6[0] ?? q6Sample[0];

  const q7Rows = live
    ? live.q7.map((row) => ({
        label: row.kind === "beverage" ? "Beverages" : "Solid food",
        value: row.appearances,
      }))
    : [
        { label: "Solid food", value: q7Sample.find((r) => r.kind === "solid food")?.appearances ?? 0 },
        { label: "Beverages", value: q7Sample.find((r) => r.kind === "beverage")?.appearances ?? 0 },
      ];
  const beverage = q7Rows.find((row) => row.label === "Beverages")?.value ?? 0;
  const solid = q7Rows.find((row) => row.label === "Solid food")?.value ?? 0;

  const statCards: [string, number][] = live
    ? [
        ["Food categories", live.stats.categories],
        ["Frames analysed", live.stats.frames],
        ["Movies", live.stats.movies],
        ["Clips", live.stats.clips],
        ["Mentions found (sample)", stats.mentions_found],
        ["Scene descriptions (sample)", stats.described_found],
      ]
    : [
        ["Food categories", stats.food_categories],
        ["Scenes analysed", stats.scenes_analysed],
        ["Movies analysed", stats.movies_analysed],
        ["Annotated frames", stats.annotated_frames],
        ["Mentions found", stats.mentions_found],
        ["Scene descriptions", stats.described_found],
      ];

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
            Detector answers (Q1, Q6, Q7) come from the published pipeline data
            {live.updatedAt
              ? `, updated ${new Date(live.updatedAt).toLocaleDateString()}`
              : ""}
            {live.modelVersion ? ` (model ${live.modelVersion})` : ""}
            {live.sample ? " — still a sample run" : ""}. Dialogue answers
            (Q2–Q5) still use the local sample until mention stats are
            published.
          </span>
        </div>
      ) : (
        <div role="status" className="alert mt-6">
          <span>
            These answers are computed from the sample dataset (CinePile
            sample, detector sample frames). Numbers will change once the
            weekly pipeline publishes the full warehouse tables.
          </span>
        </div>
      )}

      <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
        {statCards.map(([label, value]) => (
          <div key={label} className="card bg-base-200">
            <div className="card-body p-4">
              <p className="text-2xl font-semibold tabular-nums">
                {formatCount(value)}
              </p>
              <p className="text-sm text-base-content/70">{label}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <QuestionCard
          question="Q1. Which food categories are shown on screen most often?"
          source={live ? "live" : "sample"}
          takeaway={`${q1Top ? categoryLabel(q1Top.category) : "—"} leads with ${q1Top?.appearances ?? 0} detected frames.`}
        >
          <BarList rows={q1Rows} />
        </QuestionCard>

        <QuestionCard
          question="Q2. Which foods are mentioned most often in dialogue?"
          source="sample"
          takeaway={`${q2[0]?.food ?? "—"} is mentioned ${q2[0]?.mentions ?? 0} times, more than any other food.`}
        >
          <BarList
            rows={q2.map((row) => ({ label: row.food, value: row.mentions }))}
          />
        </QuestionCard>

        <QuestionCard
          question="Q3. In which scenes is the same food both mentioned and shown?"
          source="sample"
          takeaway={
            q3.length === 0
              ? "No scene in the sample has the same food category both mentioned and shown."
              : `${q3.length} scene${q3.length === 1 ? "" : "s"} feature${q3.length === 1 ? "s" : ""} the same food category in dialogue and on screen.`
          }
        >
          {q3.length === 0 ? null : (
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
                  {q3.map((row, index) => (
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
                          to={`/categories/${websiteSlugFor(row.category)}`}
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
          source="sample"
          takeaway={`${q4[0]?.genre ?? "—"} leads with ${q4[0]?.refs_per_100_scenes ?? 0} food references per 100 scenes.`}
        >
          <BarList
            rows={q4.map((row) => ({
              label: row.genre,
              value: row.refs_per_100_scenes,
            }))}
            format={(value) => value.toFixed(1)}
          />
        </QuestionCard>

        <QuestionCard
          question="Q5. Which food categories appear across the widest range of genres?"
          source="sample"
          takeaway={`${categoryLabel(q5[0]?.category ?? "")} appears in ${q5[0]?.genres.length ?? 0} different genres.`}
        >
          <BarList
            rows={q5.map((row) => ({
              label: categoryLabel(row.category),
              value: row.genres.length,
              href: `/categories/${websiteSlugFor(row.category)}`,
            }))}
          />
        </QuestionCard>

        <QuestionCard
          question="Q6. Which movies feature the highest number of food references?"
          source={live ? "live" : "sample"}
          takeaway={
            live
              ? `${q6Top?.movie ?? "—"} has the most frames with food detections (${q6Top?.references ?? 0}).`
              : `${q6Top?.movie ?? "—"} tops the list with ${q6Top?.references ?? 0} food references.`
          }
        >
          <BarList rows={q6Rows} />
        </QuestionCard>

        <QuestionCard
          question="Q7. Are beverages shown more often than solid food?"
          source={live ? "live" : "sample"}
          takeaway={
            beverage > solid
              ? `Yes — beverages appear ${beverage} times vs ${solid} for solid food.`
              : `No — solid food appears ${solid} times vs ${beverage} for beverages.`
          }
        >
          <BarList rows={q7Rows} />
        </QuestionCard>
      </div>
    </main>
  );
}
