import type { Route } from "./+types/research";
import researchData from "~/data/research.json";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "Research findings · Tasty Screen" },
    {
      name: "description",
      content: "Answers to seven business questions about food in movies.",
    },
  ];
}

type AnswerRow = Record<string, string | number | string[] | null>;

const data = researchData as unknown as {
  generated_at: string;
  sample: boolean;
  stats: Record<string, number>;
  answers: Record<"q1" | "q2" | "q3" | "q4" | "q5" | "q6" | "q7", AnswerRow[]>;
};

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
  rows: { label: string; value: number }[];
  format?: (value: number) => string;
}) {
  const max = Math.max(...rows.map((row) => row.value), 1);
  return (
    <ul className="mt-4 space-y-2">
      {rows.map((row) => (
        <li key={row.label} className="flex items-center gap-3">
          <span className="w-36 shrink-0 truncate text-sm sm:w-48">
            {row.label}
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
  children,
}: {
  question: string;
  takeaway: string;
  children: React.ReactNode;
}) {
  return (
    <section className="card bg-base-200">
      <div className="card-body">
        <h2 className="card-title text-lg">{question}</h2>
        <p className="text-sm text-base-content/70">{takeaway}</p>
        {children}
      </div>
    </section>
  );
}

export default function ResearchPage() {
  const { stats, answers } = data;

  const q1 = answers.q1 as { category: string; appearances: number }[];
  const q2 = answers.q2 as { food: string; mentions: number }[];
  const q3 = answers.q3 as {
    movie: string;
    clip_title: string | null;
    category: string;
    foods_mentioned: string[];
  }[];
  const q4 = answers.q4 as {
    genre: string;
    scenes: number;
    references: number;
    refs_per_100_scenes: number;
  }[];
  const q5 = answers.q5 as { category: string; genres: string[] }[];
  const q6 = answers.q6 as {
    movie: string;
    year: number;
    genre: string | null;
    references: number;
    foods: number;
    categories: number;
    scenes: number;
  }[];
  const q7 = answers.q7 as { kind: string; appearances: number }[];

  const solid = q7.find((row) => row.kind === "solid food")?.appearances ?? 0;
  const beverage = q7.find((row) => row.kind === "beverage")?.appearances ?? 0;

  return (
    <main className="mx-auto w-full max-w-6xl px-4 py-8">
      <h1 className="text-3xl font-semibold">Food in cinema: findings</h1>
      <p className="mt-2 max-w-2xl text-base-content/70">
        Answers to seven business questions about how food appears on screen and
        in dialogue across the movie clips we analyse.
      </p>

      {data.sample ? (
        <div role="status" className="alert mt-6">
          <span>
            These answers are computed from the sample dataset (CinePile
            sample, detector sample frames). Numbers will change once the
            weekly pipeline publishes the full warehouse tables.
          </span>
        </div>
      ) : null}

      <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
        {[
          ["Food categories", stats.food_categories],
          ["Scenes analysed", stats.scenes_analysed],
          ["Movies analysed", stats.movies_analysed],
          ["Annotated frames", stats.annotated_frames],
          ["Mentions found", stats.mentions_found],
          ["Scene descriptions", stats.described_found],
        ].map(([label, value]) => (
          <div key={label} className="card bg-base-200">
            <div className="card-body p-4">
              <p className="text-2xl font-semibold tabular-nums">
                {formatCount(value as number)}
              </p>
              <p className="text-sm text-base-content/70">{label}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <QuestionCard
          question="Q1. Which food categories are shown on screen most often?"
          takeaway={`${categoryLabel(q1[0]?.category ?? "")} leads with ${q1[0]?.appearances ?? 0} on-screen appearances.`}
        >
          <BarList
            rows={q1.map((row) => ({
              label: categoryLabel(row.category),
              value: row.appearances,
            }))}
          />
        </QuestionCard>

        <QuestionCard
          question="Q2. Which foods are mentioned most often in dialogue?"
          takeaway={`${q2[0]?.food ?? "—"} is mentioned ${q2[0]?.mentions ?? 0} times, more than any other food.`}
        >
          <BarList
            rows={q2.map((row) => ({ label: row.food, value: row.mentions }))}
          />
        </QuestionCard>

        <QuestionCard
          question="Q3. In which scenes is the same food both mentioned and shown?"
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
                      <td>{categoryLabel(row.category)}</td>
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
          takeaway={`${categoryLabel(q5[0]?.category ?? "")} appears in ${q5[0]?.genres.length ?? 0} different genres.`}
        >
          <BarList
            rows={q5.map((row) => ({
              label: categoryLabel(row.category),
              value: row.genres.length,
            }))}
          />
        </QuestionCard>

        <QuestionCard
          question="Q6. Which movies feature the highest number of food references?"
          takeaway={`${q6[0]?.movie ?? "—"} tops the list with ${q6[0]?.references ?? 0} food references.`}
        >
          <BarList
            rows={q6.map((row) => ({
              label: `${row.movie} (${row.year})`,
              value: row.references,
            }))}
          />
        </QuestionCard>

        <QuestionCard
          question="Q7. Are beverages shown more often than solid food?"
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
