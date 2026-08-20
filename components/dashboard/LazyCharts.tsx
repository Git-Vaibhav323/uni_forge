"use client";

import dynamic from "next/dynamic";
import { Skeleton } from "@/components/ui/Skeleton";

/**
 * Recharts, loaded only when a chart is actually going to be drawn.
 *
 * Recharts is by far the heaviest dependency in the app — importing it
 * statically put ~110 kB of the dashboard's first load in front of content the
 * user has not scrolled to, on the one screen that is already doing the most
 * work. Splitting it out means the report header, the executive summary and
 * the headline numbers paint from a bundle the size of every other route, and
 * the charts fill in behind them.
 *
 * `ssr: false` is deliberate: these render an SVG sized by a ResponsiveContainer
 * that measures the DOM, so the server pass produces nothing useful anyway.
 * Each placeholder reserves the chart's real height so nothing below it jumps.
 */

function ChartFallback({ height = 200 }: { height?: number }) {
  return <Skeleton className="w-full" style={{ height }} />;
}

export const CompletenessDonut = dynamic(
  () => import("./Charts").then((m) => m.CompletenessDonut),
  { ssr: false, loading: () => <ChartFallback /> }
);

export const EstablishedBar = dynamic(
  () => import("./Charts").then((m) => m.EstablishedBar),
  { ssr: false, loading: () => <ChartFallback /> }
);

export const EvidenceCoverageChart = dynamic(
  () => import("./Charts").then((m) => m.EvidenceCoverageChart),
  { ssr: false, loading: () => <ChartFallback /> }
);

export const ReviewActivityChart = dynamic(
  () => import("./Charts").then((m) => m.ReviewActivityChart),
  { ssr: false, loading: () => <ChartFallback /> }
);
