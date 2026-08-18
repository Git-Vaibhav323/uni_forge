"use client";

import {
  Bar,
  BarChart,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type {
  CompletenessBreakdown,
  EstablishedBreakdown,
  EvidenceCoverageRow,
  ReviewActivityRow,
  Slice,
} from "@/lib/analytics";

/**
 * Charts for the report dashboard.
 *
 * Colours are the same hexes as the Tailwind tokens (text-verified,
 * text-conflict, …) because Recharts paints SVG fills, not classes — keep
 * these in sync with tailwind.config.ts if the palette moves.
 *
 * Every chart is wrapped in a figure with a caption and a visually hidden
 * table, so the numbers are readable without seeing the picture.
 */

const TOKEN: Record<Slice["tone"], string> = {
  verified: "#2F6E4E",
  review: "#A75A0A",
  conflict: "#9A2E2E",
  missing: "#C7C3B6",
  accent: "#1F5AA6",
};

const AXIS = {
  stroke: "#9C998E",
  fontSize: 11,
  fontFamily: "var(--font-plex-mono)",
};

const tooltipStyle = {
  background: "#FBFAF6",
  border: "1px solid #DEDBD1",
  borderRadius: 3,
  fontSize: 12,
} as const;

function Figure({
  title,
  caption,
  table,
  children,
}: {
  title: string;
  caption: string;
  table: { label: string; value: string | number }[];
  children: React.ReactNode;
}) {
  return (
    <figure className="m-0">
      <div aria-hidden="true">{children}</div>
      <figcaption className="mt-2 text-[12px] leading-relaxed text-muted">
        {caption}
      </figcaption>
      <table className="sr-only">
        <caption>{title}</caption>
        <tbody>
          {table.map((row) => (
            <tr key={row.label}>
              <th scope="row">{row.label}</th>
              <td>{row.value}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}

export function CompletenessDonut({
  data,
}: {
  data: CompletenessBreakdown;
}) {
  return (
    <Figure
      title="Record completeness"
      caption={`${data.citedPercent}% of ${data.total} fields carry a citation. Withheld fields claim a value with no source behind it; gaps have no value at all.`}
      table={data.slices.map((s) => ({ label: s.name, value: s.value }))}
    >
      <div className="h-[200px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data.slices}
              dataKey="value"
              nameKey="name"
              innerRadius={48}
              outerRadius={74}
              paddingAngle={1}
              stroke="none"
              isAnimationActive={false}
            >
              {data.slices.map((slice) => (
                <Cell key={slice.name} fill={TOKEN[slice.tone]} />
              ))}
            </Pie>
            <Tooltip contentStyle={tooltipStyle} />
            <Legend
              verticalAlign="bottom"
              height={24}
              formatter={(value) => (
                <span style={{ fontSize: 12, color: "#6B6960" }}>{value}</span>
              )}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </Figure>
  );
}

export function EstablishedBar({ data }: { data: EstablishedBreakdown }) {
  return (
    <Figure
      title="Established vs not established"
      caption="Established means a publishable status and a citation together. A status on its own is not proof, so those fields sit on the right."
      table={[
        { label: "Established", value: data.established },
        { label: "Not established", value: data.notEstablished },
      ]}
    >
      <div className="h-[200px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data.rows} layout="vertical" barSize={26}>
            <XAxis type="number" allowDecimals={false} {...AXIS} />
            <YAxis type="category" dataKey="name" hide />
            <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "#EDECE7" }} />
            <Legend
              formatter={(value) => (
                <span style={{ fontSize: 12, color: "#6B6960" }}>{value}</span>
              )}
            />
            <Bar
              dataKey="established"
              name="Established"
              stackId="a"
              fill={TOKEN.verified}
              isAnimationActive={false}
            />
            <Bar
              dataKey="notEstablished"
              name="Not established"
              stackId="a"
              fill={TOKEN.missing}
              isAnimationActive={false}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Figure>
  );
}

export function EvidenceCoverageChart({
  data,
}: {
  data: EvidenceCoverageRow[];
}) {
  return (
    <Figure
      title="Evidence coverage by source"
      caption="Where the record came from. Your typed answers count as a source in their own right."
      table={data.map((row) => ({ label: row.name, value: row.count }))}
    >
      <div className="h-[200px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} barSize={28}>
            <XAxis dataKey="name" {...AXIS} interval={0} />
            <YAxis allowDecimals={false} {...AXIS} width={28} />
            <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "#EDECE7" }} />
            <Bar
              dataKey="count"
              name="Sources"
              fill={TOKEN.accent}
              isAnimationActive={false}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Figure>
  );
}

export function ReviewActivityChart({ data }: { data: ReviewActivityRow[] }) {
  return (
    <Figure
      title="Review activity"
      caption="Holds raised on this job, by the day they were raised, split into decided and still waiting."
      table={data.flatMap((row) => [
        { label: `${row.name} — resolved`, value: row.resolved },
        { label: `${row.name} — pending`, value: row.pending },
      ])}
    >
      <div className="h-[200px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} barSize={24}>
            <XAxis dataKey="name" {...AXIS} interval={0} />
            <YAxis allowDecimals={false} {...AXIS} width={28} />
            <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "#EDECE7" }} />
            <Legend
              formatter={(value) => (
                <span style={{ fontSize: 12, color: "#6B6960" }}>{value}</span>
              )}
            />
            <Bar
              dataKey="resolved"
              name="Resolved"
              stackId="r"
              fill={TOKEN.verified}
              isAnimationActive={false}
            />
            <Bar
              dataKey="pending"
              name="Pending"
              stackId="r"
              fill={TOKEN.conflict}
              isAnimationActive={false}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Figure>
  );
}
