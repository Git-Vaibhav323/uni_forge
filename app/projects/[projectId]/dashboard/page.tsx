"use client";

import { ReportDashboard } from "@/components/dashboard/ReportDashboard";

/** Step 5: the report hub. Replaces the old Overview and Outputs tabs. */
export default function DashboardStepPage({
  params,
}: {
  params: { projectId: string };
}) {
  return <ReportDashboard projectId={params.projectId} />;
}
