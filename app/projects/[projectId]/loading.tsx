import { Skeleton, SkeletonCard } from "@/components/ui/Skeleton";

/**
 * The job workspace, before its shell mounts.
 *
 * This is the screen behind "Open job". It draws the header band and the
 * stepper rail at their real sizes, so when the job lands the layout is
 * already the right shape and only the text fills in.
 */
export default function JobWorkspaceLoading() {
  return (
    <div className="flex min-h-full flex-col">
      <div className="border-b border-line bg-panel px-4 py-3 sm:px-6">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-2">
            <Skeleton className="h-4 w-52" />
            <Skeleton className="h-3 w-36" />
          </div>
          <div className="flex gap-2">
            <Skeleton className="h-7 w-20" />
            <Skeleton className="h-7 w-28" />
          </div>
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-6 w-24" />
          ))}
        </div>
      </div>
      <div className="flex-1 space-y-4 px-4 py-5 sm:px-6">
        <SkeletonCard bodyLines={2} />
        <div className="grid gap-4 lg:grid-cols-2">
          <SkeletonCard bodyLines={4} />
          <SkeletonCard bodyLines={4} />
        </div>
      </div>
    </div>
  );
}
