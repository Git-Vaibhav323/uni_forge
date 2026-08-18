"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { stepHref } from "@/lib/workflow";

/**
 * Migration shim for the old Outputs tab. Downloads, QA notes and the preview
 * all live on the report dashboard now.
 */
export default function OutputsRedirectPage({
  params,
}: {
  params: { projectId: string };
}) {
  const router = useRouter();
  const { projectId } = params;

  useEffect(() => {
    router.replace(stepHref(projectId, "report"));
  }, [projectId, router]);

  return (
    <p className="font-mono text-[11px] text-faint">
      Outputs moved to the report dashboard — taking you there…
    </p>
  );
}
