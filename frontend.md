# ForgeData — Frontend Performance, UX & Hackathon-Grade UI Overhaul

You are working on **ForgeData**, a Next.js frontend for an evidence-grounded product intelligence platform.

The application already has a functioning backend and API contract. Your job is to **deeply audit, diagnose, optimize, and redesign the frontend** so it feels like a polished, fast, professional hackathon-winning product rather than an AI-generated dashboard.

## CRITICAL CONTEXT

Read these files before making changes:

* `README.md`
* `context.md`
* `plan.md`
* `lib/api.ts`
* `lib/types.ts`
* `lib/workflow.ts`
* `lib/analytics.ts`
* `hooks/useProjectData.ts`
* `components/job/*`
* `components/dashboard/*`
* `components/jobs/*`
* `components/questions/*`
* `components/evidence/*`
* `components/review/*`
* `components/outputs/*`
* `components/ui/*`
* all relevant `app/**` routes

The README defines the intended workflow:

Jobs Hub → New Job → Questions → Evidence → Review (conditional) → Report Dashboard.

Do NOT destroy this workflow.

The backend is already live and the frontend is supposed to communicate through the existing API layer. The README explicitly states that the backend contract should remain unchanged and that the frontend already uses `lib/api.ts`, `lib/types.ts`, and `hooks/useProjectData.ts`.

Your work must therefore be primarily a **frontend performance + UX + visual-quality overhaul**, while fixing frontend/API interaction problems when they are responsible for the apparent freezes.

---

# 1. FIRST: DIAGNOSE THE 2–3 MINUTE FREEZES

This is the highest priority.

Current problem:

When I click actions such as:

* Open Job
* Print
* Download
* Generate
* Upload
* Add source
* Re-scan
* Answer question
* Navigate between workflow steps

the UI sometimes appears completely frozen for 2–3 minutes.

There is:

* no loading indicator
* no progress state
* no immediate visual feedback
* no clear distinction between frontend freeze and backend latency
* sometimes the UI makes me think the backend is dead

DO NOT simply add spinners everywhere.

Find the actual cause.

Audit for:

* synchronous/blocking work in client components
* expensive renders
* unnecessary API calls
* duplicate API calls
* sequential requests that could be parallelized
* waterfalls
* unnecessary refetching
* large objects being passed through React trees
* excessive state updates
* expensive derived calculations
* charts recalculating unnecessarily
* unnecessary `useEffect` chains
* incorrect dependency arrays
* repeated Supabase/database fetching
* API calls triggered during render
* API calls triggered repeatedly because of component remounts
* router navigation waiting for unnecessary data
* server/client component misuse
* expensive JSON parsing
* large payloads
* unnecessary polling
* image/file processing happening on the main thread
* synchronous PDF/markdown processing in the browser
* download/print generation blocking UI
* promises that are awaited before UI state is updated
* Suspense boundaries that are missing
* transitions that are missing
* loading states that are missing
* error states that are missing

Use browser-performance thinking.

For every expensive interaction, structure it approximately as:

1. User clicks
2. UI responds IMMEDIATELY
3. Button enters pending state
4. User sees what is happening
5. Async operation executes
6. UI updates progressively
7. Success/error state appears

NEVER allow a user interaction to look dead.

---

# 2. DO NOT HIDE BACKEND PROBLEMS

Very important:

If an API request genuinely takes 2 minutes, DO NOT fake a fast UI.

Instead:

* immediately show the request is running
* show the operation name
* show useful progress where possible
* show elapsed/waiting state if appropriate
* allow safe cancellation/navigation where possible
* show meaningful errors
* expose enough information that a developer can determine whether the bottleneck is frontend or backend

Example:

Instead of:

> Print

button freezes for 2 minutes.

Create:

> Preparing report…
> Validating evidence…
> Generating artifact…

if those stages can actually be determined.

If the backend only exposes one long-running operation, use:

> Generating report…
> This can take a moment while ForgeData validates the report.

Never invent progress percentages or fake backend stages.

---

# 3. PERFORMANCE AUDIT

Audit the entire frontend.

Look for unnecessary requests such as:

```text
listProjects
getProject
listQuestions
listAttributes
listReviewItems
listOutputs
```

being repeatedly called when the data is already available.

The README says:

`components/job/JobProvider.tsx` loads job data once per job and shares it down.

Respect that architecture.

Make the data flow efficient.

Prefer:

* cached data
* request deduplication
* parallel fetching with `Promise.all()` where safe
* stale-while-revalidate patterns
* optimistic UI where safe
* local state updates after mutations
* selective refetching instead of refetching everything
* memoization where it actually helps
* stable props
* component-level loading states

Do NOT blindly add `useMemo` and `useCallback` everywhere.

Optimize based on actual expensive work.

---

# 4. SUPABASE / DATA FETCHING

The project can use Supabase/Postgres/object storage depending on environment.

Audit every frontend data access path.

If Supabase is being called directly from the frontend anywhere:

* identify it
* determine whether it should go through the existing API/gateway
* eliminate unnecessary round trips
* avoid fetching entire records when only a subset is required
* avoid repeated subscriptions
* clean up subscriptions correctly
* avoid duplicate realtime listeners
* ensure requests are cancelled when components unmount where possible
* avoid fetching data for hidden/inactive screens

If Supabase is already behind the backend API, optimize the frontend API consumption rather than bypassing the architecture.

DO NOT introduce an entirely new data-fetching library unless there is a strong reason.

First understand the existing architecture.

---

# 5. NAVIGATION MUST FEEL INSTANT

The application should feel extremely responsive.

For every navigation action:

* Open Job
* Questions
* Evidence
* Review
* Dashboard
* Context
* Back
* Resume

provide immediate feedback.

Use appropriate Next.js navigation techniques.

Preload routes where useful.

Avoid unnecessary blocking data fetching before navigation.

Use loading UI at the correct route/component level.

Use skeletons rather than blank screens.

A user should never wonder:

> "Did my click even work?"

---

# 6. BUTTONS NEED A COMPLETE OVERHAUL

The current buttons/cards feel generic and AI-generated.

Fix them.

Every interactive button needs:

* clear visual hierarchy
* hover state
* active state
* disabled state
* loading state
* focus state
* appropriate icon
* correct cursor behavior
* accessible label
* no layout jump when loading

Example:

Instead of a generic:

`Open Job`

make it feel like a deliberate product interaction:

`Open workspace →`

with a subtle arrow/motion.

But DO NOT overdo animations.

Animations should communicate state, not decoration.

---

# 7. CARD DESIGN OVERHAUL

The job cards are extremely important because the Jobs Hub is the first impression.

The README says cards contain:

* job name
* work type
* deliverable
* % cited
* status
* file count
* open issues
* last touched

Design these as **premium case/workspace cards**, not generic SaaS cards.

Each card should immediately communicate:

### Identity

Job name + type

### Health

Evidence/citation coverage

### Status

Open / Generated / Blocked

### Activity

Last touched

### Attention

Open issues / review holds

### Action

A clear primary CTA

Use hierarchy, whitespace, subtle borders, restrained shadows and strong typography.

Avoid:

* excessive rounded cards
* random gradients
* excessive glassmorphism
* giant icons
* emoji
* meaningless badges
* rainbow colors
* huge shadows
* "AI startup landing page" aesthetics

---

# 8. CREATE A REAL DESIGN SYSTEM

Do not randomly style individual components.

Create a consistent visual language.

Establish:

### Typography

Use a modern professional font stack.

Prioritize:

* excellent readability
* strong hierarchy
* compact labels
* clear numerical typography

Suggested direction:

* Inter / Geist-like sans typography
* strong display weight
* neutral body text
* compact metadata

### Color system

The product is about:

**evidence, engineering, trust, verification, decisions.**

The visual identity should therefore feel:

* technical
* precise
* trustworthy
* modern
* premium
* industrial

Avoid generic "purple AI SaaS" styling.

Build a restrained palette around:

* near-black / deep slate
* warm/off-white or very light neutral backgrounds
* one strong accent
* semantic green for verified/success
* amber for attention
* red only for genuine errors/conflicts
* muted blue/cyan only where useful

Use semantic tokens.

Example conceptual system:

```text
background
surface
surface-elevated
border
text-primary
text-secondary
text-muted
accent
success
warning
danger
info
```

Do not hardcode dozens of unrelated colors.

---

# 9. MAKE THE PRODUCT LOOK LIKE A REAL INDUSTRIAL INTELLIGENCE TOOL

The design should communicate:

> "This is a serious evidence and decision platform."

Not:

> "This is a Tailwind demo."

Use visual cues inspired by:

* engineering software
* technical documentation
* modern enterprise tools
* premium developer tools
* industrial control interfaces

But keep it approachable.

The product should feel like a hybrid of:

**Linear + Vercel + modern engineering software**

without copying any of them.

---

# 10. JOB WORKSPACE EXPERIENCE

The active job should feel like a "case file".

The shared JobShell should become one of the strongest parts of the UI.

The header should clearly show:

```text
FORGEDATA
│
Job Name
Work type · Deliverable

Setup → Questions → Evidence → Review → Report

                         Context   Download
```

Improve:

* stepper
* active state
* completed state
* blocked state
* review state
* mobile state

The user should always understand:

1. where they are
2. what has been completed
3. what remains
4. what needs attention
5. what the next action is

---

# 11. QUESTIONS EXPERIENCE

Questions should NOT look like a generic form.

Make it feel like an intelligent verification workflow.

Show:

* question
* why it matters
* answer controls
* evidence status
* completion
* source context when available
* next/previous controls

Make the primary interaction obvious.

Use progressive disclosure.

Avoid showing too much information at once.

The question experience should feel focused.

---

# 12. EVIDENCE EXPERIENCE

Evidence is one of ForgeData's strongest differentiators.

Make it visually impressive.

The interface should clearly distinguish:

### Source

PDF / URL / uploaded image / user input

### Extracted fact

What was actually found

### Citation

Where it came from

### Verification state

Verified / Conflicting / Unverified / Withheld

### Action

Rescan / inspect / resolve

This should visually communicate:

> "Every claim has provenance."

That is a major hackathon selling point.

Do NOT make it look like a generic file uploader.

---

# 13. REVIEW EXPERIENCE

Review is where the product demonstrates trust.

Make conflicts visually obvious but professional.

For a conflict, show something conceptually like:

```text
FIELD
Maximum Pressure

SOURCE A
285 PSI
Manufacturer Datasheet
Page 12

SOURCE B
287 PSI
Catalog

        CONFLICT

[Accept A] [Accept B] [Investigate]
```

Do not invent actions that the backend does not support.

Use whatever actions already exist in the API.

Make high-risk decisions feel deliberate.

---

# 14. DASHBOARD / REPORT SCREEN

This is the **hero screen** of the application.

The README explicitly defines the report dashboard as the replacement for Overview + Outputs and includes:

* Executive summary
* Download
* Print
* Completeness
* Established vs not established
* Evidence coverage
* Review activity
* New vs old
* Gap list
* QA notes

Turn this into a polished executive dashboard.

The dashboard should NOT look like:

"8 cards + 4 random charts"

Instead create a visual narrative:

### Header

Report status + job identity + primary actions

### Executive Summary

Strong editorial summary

### Evidence Health

Large completeness metric

### Verification

Established vs not established

### Evidence Coverage

Sources and coverage

### Review

Only show when meaningful

### Gaps

Actionable unresolved items

### QA

Trust / publication status

Use charts only where they communicate something meaningful.

The README explicitly says analytics are derived client-side and that charts should render empty states rather than fabricated data.

Preserve that principle.

---

# 15. PRINT / DOWNLOAD UX

The Print button is currently one of the interactions that can appear frozen.

Fix this interaction completely.

Before triggering the async operation:

* immediately change button state
* disable duplicate clicks
* display meaningful progress
* preserve layout
* show success state when complete
* show actionable error state if it fails

Example:

```text
[ Print report ]
        ↓
[ Generating report… ]
        ↓
[ Report ready ✓ ]
```

Do not fake progress.

If generation is backend-bound, communicate that honestly.

Also prevent accidental duplicate `generateOutput()` calls.

---

# 16. LOADING STATES

Every major screen needs intentional loading states.

Create reusable patterns for:

* page loading
* card loading
* dashboard loading
* chart loading
* table loading
* button loading
* mutation loading
* upload loading
* report generation loading

Use skeletons where appropriate.

Do NOT use a single full-screen spinner for everything.

Skeletons should resemble the final layout.

---

# 17. ERROR STATES

Every async operation needs:

* understandable error message
* retry option where safe
* preserved user state
* no silent failure
* no console-only errors

Example:

Bad:

> Error 500

Better:

> We couldn't load this job.
> The workspace API didn't respond.
> Try again.

Developer details can remain in console/dev diagnostics.

---

# 18. EMPTY STATES

Design intentional empty states.

Examples:

No jobs:

```text
Your workspace is clear.

Start a new evidence workflow
and ForgeData will guide you from
source → verification → report.

[ Start new job ]
```

No evidence:

```text
No sources yet.

Upload a datasheet or add a manufacturer URL
to begin building the evidence record.
```

No review:

Do not show an unnecessary empty Review dashboard.

Remember:

Review is conditional.

---

# 19. MICRO-INTERACTIONS

Add subtle, premium motion.

Use animation only for:

* page transitions
* card hover
* button feedback
* drawer open/close
* step completion
* status changes
* skeleton transitions
* chart appearance

Keep animation fast.

Roughly:

* 100–200ms for micro interactions
* 200–300ms for panels
* avoid excessive spring physics

Respect:

`prefers-reduced-motion`.

Do NOT turn the site into a flashy animated portfolio.

---

# 20. RESPONSIVENESS

Audit:

* desktop
* laptop
* tablet
* mobile

The application is workflow-heavy, so mobile needs special attention.

The README already specifies:

* mobile stepper becomes a progress bar
* context drawer becomes full width

Preserve and improve this behavior.

No:

* horizontal overflow
* broken charts
* overflowing tables
* buttons pushed outside cards
* text collisions
* microscopic controls

---

# 21. ACCESSIBILITY

Do not regress existing accessibility.

Preserve/improve:

* keyboard navigation
* focus states
* `aria-current`
* focus trapping
* Escape handling
* screen-reader labels
* reduced motion
* contrast
* semantic HTML

The existing README already specifies accessibility requirements for the stepper, context menu and charts.

Keep them.

---

# 22. PERFORMANCE BUDGET

Target:

### Interaction

First visible response:

**<100ms perceived**

### Navigation

Immediate transition/loading UI:

**<100ms**

### Local rendering

Avoid expensive synchronous work on the main thread.

### Data

No duplicate API request without a clear reason.

### Dashboard

Do not recalculate all analytics on every small state change.

### Jobs Hub

Do not refetch the entire job list after every small interaction unless necessary.

### React

Reduce unnecessary re-renders.

Use React DevTools/profiling reasoning where possible.

---

# 23. NEXT.JS OPTIMIZATION

Audit the app for correct Server/Client Component boundaries.

Prefer Server Components where appropriate.

Keep client components focused on interactive behavior.

Avoid turning entire routes into `"use client"` unnecessarily.

Use:

* route-level loading UI
* Suspense where useful
* streaming where useful
* route prefetching
* dynamic imports for heavy UI
* lazy loading charts where appropriate

Do NOT introduce complexity merely for the sake of optimization.

---

# 24. CHART OPTIMIZATION

The project uses Recharts.

Make charts:

* responsive
* lightweight
* visually consistent
* accessible
* meaningful

Lazy-load heavy chart components if useful.

Do not render charts before their data exists.

Do not animate charts excessively.

Do not fabricate empty data.

---

# 25. DO NOT BREAK BACKEND CONTRACTS

This is critical.

Do NOT:

* rewrite backend services
* change API semantics
* change database schema
* remove working endpoints
* change `lib/types.ts` casually
* bypass validation
* invent backend fields
* fabricate analytics
* invent evidence
* fabricate progress
* weaken QA rules

The README states:

> Every field carries its source. Nothing gets invented.

That principle applies to the frontend too.

---

# 26. SAFE API IMPROVEMENTS

You MAY improve frontend API behavior in `lib/api.ts` if necessary.

Examples:

* request deduplication
* AbortController
* timeout handling
* retry only for safe/idempotent operations
* better error parsing
* response caching
* parallel requests
* request state tracking

But first understand every call site.

Do not blindly add retries to mutations such as:

* create
* upload
* answer
* review decision
* generate output

unless duplicate execution is impossible or safely handled.

---

# 27. CREATE A GLOBAL INTERACTION SYSTEM

Build reusable patterns for:

### Button

```text
idle
hover
active
loading
success
error
disabled
```

### Async operation

```text
idle
pending
success
error
```

### Data loading

```text
loading
loaded
empty
error
```

This should eliminate inconsistent UI behavior.

---

# 28. TOAST / NOTIFICATION SYSTEM

Introduce a restrained notification system if one does not already exist.

Use it for:

* successful upload
* report generated
* answer saved
* review decision saved
* download ready
* recoverable errors

Do NOT spam the user.

Notifications should be concise.

---

# 29. VISUAL HIERARCHY

Perform a full visual audit.

Ask for every screen:

> What is the single most important thing the user should see?

Then make that element dominant.

Reduce:

* unnecessary borders
* redundant labels
* excessive badges
* excessive card nesting
* visual noise
* decorative gradients
* giant empty spaces
* meaningless icons

Increase:

* whitespace
* typography hierarchy
* alignment
* information density where useful
* semantic color
* clear CTAs

---

# 30. REMOVE "AI-GENERATED UI" FEEL

This is extremely important.

The final product should NOT have the common AI-generated frontend patterns:

❌ Purple/blue gradients everywhere
❌ Glassmorphism everywhere
❌ Huge rounded cards
❌ Random glowing effects
❌ Excessive pills
❌ Generic "Dashboard" layouts
❌ Emoji icons
❌ Excessive shadows
❌ Every section inside a card
❌ Giant hero headings
❌ Random decorative blobs
❌ Over-animated buttons
❌ Inconsistent spacing
❌ Generic Lucide icon spam

Instead:

✅ Editorial hierarchy
✅ Precise spacing
✅ Restrained palette
✅ Strong typography
✅ Technical/industrial visual language
✅ Meaningful data visualization
✅ Intentional interactions
✅ High information clarity
✅ Professional density
✅ Subtle motion

---

# 31. HACKATHON-FIRST THINKING

Optimize specifically for judging.

A judge should understand ForgeData within 15 seconds.

The first screen should communicate:

> "ForgeData turns fragmented technical sources into validated, evidence-backed decisions and reports."

The UI should visually reinforce:

**Input → Evidence → Verification → Review → Decision → Report**

Make this journey obvious.

The product's differentiators are:

1. Evidence grounding
2. Source citations
3. Conflict detection
4. Human review
5. Compatibility/BOM intelligence
6. QA-gated report generation
7. Provenance
8. Clear gaps instead of hallucinated answers

These should be visually obvious.

---

# 32. DO NOT MAKE A LANDING PAGE

This is an application.

Do not waste time adding a marketing landing page unless one already exists and genuinely needs improvement.

Prioritize the actual product:

* Jobs Hub
* New Job
* Job Workspace
* Questions
* Evidence
* Review
* Report Dashboard

---

# 33. IMPLEMENTATION PROCESS

Do NOT immediately start randomly editing files.

Follow this process:

### Phase 1 — Audit

Inspect the architecture and identify:

* slow interactions
* API waterfalls
* duplicate requests
* unnecessary renders
* blocking operations
* poor loading states
* poor error handling
* visual inconsistencies

Create a short internal implementation plan.

### Phase 2 — Performance

Fix the actual causes of freezing.

### Phase 3 — Interaction system

Create reusable loading/error/button/toast patterns.

### Phase 4 — Design system

Establish typography, colors, spacing, borders, radii, shadows and motion.

### Phase 5 — Jobs Hub

Redesign JobCard and the Jobs Hub.

### Phase 6 — Workspace

Redesign JobShell + Stepper + Context.

### Phase 7 — Questions

Improve question workflow.

### Phase 8 — Evidence

Make provenance/evidence the visual centerpiece.

### Phase 9 — Review

Make conflicts and decisions clear.

### Phase 10 — Dashboard

Turn the report dashboard into the hero experience.

### Phase 11 — Responsive/accessibility

Audit all breakpoints and keyboard flows.

### Phase 12 — Verification

Run:

```bash
npm run typecheck
npm run lint
npm run build
```

Fix all errors.

Do not leave TypeScript errors.

Do not leave lint errors.

Do not leave broken imports.

---

# 34. BEFORE/AFTER VALIDATION

After implementation, test these exact flows:

### Flow 1

Jobs Hub → Open Job

Expected:

Immediate visual feedback.

No apparent freeze.

### Flow 2

Open Job → Questions

Expected:

Immediate navigation/loading state.

### Flow 3

Answer question

Expected:

Button immediately changes state.

No duplicate requests.

### Flow 4

Upload evidence

Expected:

Immediate upload state + progress if available.

### Flow 5

Re-scan evidence

Expected:

Clear pending state.

### Flow 6

Review decision

Expected:

Immediate feedback.

### Flow 7

Generate/Print report

Expected:

No frozen UI.

Clear async generation state.

### Flow 8

Download

Expected:

Immediate feedback and no duplicate downloads.

### Flow 9

Refresh job

Expected:

Correct workflow state restored.

### Flow 10

Navigate back and forth

Expected:

No unnecessary refetch storm.

---

# 35. IMPORTANT: DON'T JUST MAKE IT PRETTY

A visually beautiful site that still freezes is a failure.

A fast site with ugly UI is also incomplete.

The objective is:

**Performance + UX + Visual quality + Product clarity.**

Think like:

* senior frontend engineer
* product designer
* performance engineer
* hackathon judge

simultaneously.

---

# 36. FINAL QUALITY BAR

When finished, ForgeData should feel like a serious production product.

The user experience should be:

**Fast**
→ clicks immediately respond.

**Clear**
→ users always know what is happening.

**Trustworthy**
→ evidence and provenance are obvious.

**Focused**
→ one primary action per screen.

**Premium**
→ typography, spacing and interaction quality feel intentional.

**Technical**
→ visual language fits engineering/product intelligence.

**Hackathon-ready**
→ a judge can immediately understand why this product is different.

---

# FINAL INSTRUCTION

Start by inspecting the actual codebase.

Do not assume the cause of the 2–3 minute freezes.

Find the bottlenecks first.

Then implement the fixes.

Do not rewrite working architecture just to make the code look cleaner.

Do not fabricate backend functionality.

Do not fabricate progress.

Do not break the existing API contract.

Do not remove existing product functionality.

Prioritize correctness and performance first, then visual refinement.

At the end, provide a concise summary containing:

1. Root causes of the slow/freezing interactions
2. Performance fixes implemented
3. API/data-fetching improvements
4. Major UI/UX changes
5. Design-system changes
6. Accessibility improvements
7. Files/components changed
8. Validation commands run and their results
9. Any remaining bottlenecks that are genuinely backend-related

The final result should feel like a **high-end evidence intelligence product**, not an AI-generated dashboard template.\
