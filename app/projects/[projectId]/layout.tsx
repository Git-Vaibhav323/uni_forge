import { JobProvider } from "@/components/job/JobProvider";
import { JobShell } from "@/components/job/JobShell";

/**
 * Active-job shell.
 *
 * The horizontal tab bar is gone. Job data is loaded once here and shared with
 * the header, the stepper, the context menu and the step body underneath.
 */
export default function ProjectLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: { projectId: string };
}) {
  return (
    <JobProvider projectId={params.projectId}>
      <JobShell>{children}</JobShell>
    </JobProvider>
  );
}
