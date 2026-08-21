import { SkeletonJobCard } from "@/components/ui/Skeleton";
import { Skeleton } from "@/components/ui/Skeleton";

/**
 * Shown the moment a navigation to the hub starts, before the client component
 * mounts. Without this the browser sits on the previous screen and the click
 * looks like it did nothing.
 */
export default function JobsHubLoading() {
  return (
    <div className="px-4 py-6 sm:px-6">
      <header className="mb-4 flex flex-wrap items-end justify-between gap-4">
        <div className="space-y-2">
          <Skeleton className="h-5 w-48" />
          <Skeleton className="h-3 w-80 max-w-full" />
        </div>
        <Skeleton className="h-9 w-32" />
      </header>
      <div className="mb-4 flex gap-4 border-b border-[var(--glass-border-soft)] pb-2">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-4 w-16" />
        ))}
      </div>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <SkeletonJobCard key={i} />
        ))}
      </div>
    </div>
  );
}
