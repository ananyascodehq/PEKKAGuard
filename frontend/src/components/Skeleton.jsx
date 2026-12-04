// Loading placeholders shaped like the content they stand in for, so nothing jumps when it arrives.

export function Skeleton({ className = '' }) {
  return <span className={`skeleton block rounded-md ${className}`} aria-hidden="true" />
}

const WIDTHS = ['w-3/4', 'w-1/2', 'w-2/3', 'w-5/6', 'w-3/5']
const width = (i) => WIDTHS[i % WIDTHS.length]

/** Rows with a dot, a title line and a sub line: feeds and lists. */
export function SkeletonRows({ rows = 6, className = '' }) {
  return (
    <div className={className} role="status" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="flex items-start gap-3 border-b border-line/60 px-4 py-3">
          <Skeleton className="mt-1 h-2 w-2 shrink-0 rounded-full" />
          <div className="min-w-0 flex-1 space-y-2">
            <Skeleton className={`h-3 ${width(i)}`} />
            <Skeleton className={`h-2.5 ${width(i + 2)} opacity-60`} />
          </div>
          <Skeleton className="h-2.5 w-8 shrink-0" />
        </div>
      ))}
    </div>
  )
}

/** Cards of labelled chips: the policies page. */
export function SkeletonCards({ cards = 2 }) {
  return (
    <div className="grid gap-4 md:grid-cols-2" role="status" aria-label="Loading">
      {Array.from({ length: cards }, (_, c) => (
        <div key={c} className="panel">
          <div className="border-b border-line px-4 py-3.5">
            <Skeleton className="h-3.5 w-20" />
          </div>
          <div className="space-y-5 p-4">
            {Array.from({ length: 4 }, (_, i) => (
              <div key={i} className="space-y-2">
                <Skeleton className="h-2.5 w-32" />
                <div className="flex gap-1.5">
                  <Skeleton className="h-5 w-20" />
                  <Skeleton className="h-5 w-24" />
                  {i % 2 === 0 && <Skeleton className="h-5 w-16" />}
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}

/** Shown while a page's code is fetched. */
export function PageSkeleton() {
  return (
    <div className="mx-auto max-w-[1600px] space-y-4" role="status" aria-label="Loading page">
      <div className="space-y-2.5">
        <Skeleton className="h-6 w-56" />
        <Skeleton className="h-3.5 w-full max-w-md" />
      </div>
      <Skeleton className="h-28 w-full rounded-xl" />
      <div className="grid gap-4 xl:grid-cols-3">
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} className="h-80 w-full rounded-xl" />
        ))}
      </div>
    </div>
  )
}
