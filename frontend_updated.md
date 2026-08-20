# FORGEDATA — PREMIUM FRONTEND TRANSFORMATION

You are working directly inside the existing ForgeData Next.js application.

The application is now **functionally responsive**. The previous performance work fixed the major freezing/lagging problems.

Your task now is different:

> **Transform the current frontend from a generic admin dashboard into a polished, premium, animated, hackathon-quality product.**

I have provided a screenshot of the current UI as a reference.

The current interface works, but visually it is still too plain, repetitive, static and "AI-generated."

I want you to **actually modify the codebase now**.

Do NOT just give me a plan.

Do NOT explain what you could do.

**Inspect the codebase → implement the changes → test them → fix issues.**

---

# 1. CORE DESIGN DIRECTION

ForgeData is an:

> Evidence-grounded product intelligence platform for technical and industrial workflows.

The UI should communicate:

**Precision + Evidence + Engineering + Trust + Intelligence**

The final experience should feel inspired by the polish of:

* Linear
* Vercel
* Raycast
* modern developer tools
* premium engineering software

But DO NOT copy any of them.

ForgeData should have its own identity.

Avoid the typical AI-generated UI:

* excessive purple gradients
* giant rounded cards
* excessive glassmorphism
* glowing borders
* random blobs
* huge shadows
* excessive pills
* generic dashboard cards
* everything inside a card
* excessive uppercase text
* excessive monospace text
* static buttons
* no interaction feedback

---

# 2. MOST IMPORTANT: MAKE THE APP FEEL ALIVE

The current application feels too static.

I want the interface to have **subtle, premium motion throughout the product.**

Not flashy.

Not a portfolio animation.

The goal is:

> Every interaction should feel intentional and responsive.

Add motion to:

* navigation
* page transitions
* cards
* buttons
* dropdowns
* drawers
* modals
* tabs/filters
* progress bars
* loading states
* status changes
* charts
* job opening
* workflow progression

Use a consistent animation language.

---

# 3. USE FRAMER MOTION / EXISTING ANIMATION STACK IF APPROPRIATE

First inspect `package.json`.

If Framer Motion / Motion is already installed, use it.

If it isn't installed and adding it is reasonable, you may add it.

Do NOT introduce multiple animation libraries.

Use one animation system consistently.

Create reusable animation utilities/components rather than writing random animation code everywhere.

---

# 4. PAGE TRANSITIONS

This is REQUIRED.

When navigating between:

* Jobs
* New Job
* Questions
* Evidence
* Review
* Dashboard

the page should not simply disappear and instantly change.

Add a subtle transition.

Preferred feel:

```text
current page
     ↓
subtle opacity + 4–8px vertical movement
     ↓
new page
```

Keep it fast.

Approximately:

```text
150–250ms
```

Do NOT use slow cinematic transitions.

The application is a productivity tool.

---

# 5. GLOBAL TOP LOADING BAR

Add a beautiful thin loading bar at the very top of the application.

When navigation or a meaningful route transition starts:

```text
━━━━━━━━━━━━━━━━━━━━━━━━━━
```

Use the Forge accent.

Requirements:

* appears immediately
* smooth animation
* 2–3px height
* subtle glow if appropriate
* disappears cleanly
* never causes layout shift
* works in both light and dark mode

The user should immediately know:

> "My click worked."

This is especially important for:

* opening jobs
* dashboard navigation
* questions
* evidence
* review

---

# 6. NAVBAR / APP HEADER — MAJOR REDESIGN

The current top navigation/application header is too basic.

Create a **beautiful modern application navbar**.

Do not make it huge.

It should be compact, approximately:

```text
┌───────────────────────────────────────────────────────────────────────┐
│  FORGEDATA     Workspace / Job Name        Search   Theme   Context  │
└───────────────────────────────────────────────────────────────────────┘
```

Depending on the current route, dynamically show useful context.

---

# 7. NAVBAR FOR JOB WORKSPACE

Inside a job:

```text
┌────────────────────────────────────────────────────────────────────────────┐
│ ← Jobs   Q4 / Upgrade & Replacement                     Context  Download │
│          Quote                                                          │
├────────────────────────────────────────────────────────────────────────────┤
│ Setup ───── Questions ───── Evidence ───── Review ───── Report             │
└────────────────────────────────────────────────────────────────────────────┘
```

The workflow stepper should feel integrated into the header.

Do NOT make it look like five random tabs.

Remember the product workflow is:

**Setup → Questions → Evidence → Review → Report**

Review is conditional.

---

# 8. NAVBAR INTERACTIONS

Add:

### Hover

Subtle background transition.

### Active

Clear accent indicator.

### Navigation

Small directional motion.

### Back button

Arrow moves slightly on hover.

### Theme toggle

Smooth icon transition.

### Context

Drawer icon/button animates into active state.

### Download

Shows loading state while preparing.

Everything should respond immediately.

---

# 9. SIDEBAR REDESIGN

The current sidebar is too static.

Transform it into a premium application navigation.

Structure:

```text
FORGEDATA
Evidence intelligence

────────────────────

WORKSPACE

▣ Jobs
＋ Start new job

────────────────────

RECENT
optional

────────────────────

◐ Theme
```

Use icons carefully.

Do not put an icon on every tiny piece of text.

The active navigation item should have:

* subtle background
* accent indicator
* slightly stronger typography
* smooth transition

Example:

```text
Jobs
████
```

where the accent indicator subtly animates when navigation changes.

---

# 10. COLLAPSIBLE SIDEBAR

If the architecture allows it without causing complexity, make the sidebar collapsible.

Expanded:

```text
[icon] Jobs
[icon] Start new job
```

Collapsed:

```text
[icon]
[icon]
```

Add tooltips for collapsed navigation.

Animate the width smoothly.

Do NOT force this feature if it would destabilize the current layout.

---

# 11. MOBILE NAVIGATION

On mobile:

* sidebar becomes a drawer
* navbar remains compact
* menu button opens drawer
* drawer animates from the side
* backdrop fades in
* Escape closes it
* focus is trapped appropriately

Do not simply hide navigation.

---

# 12. THEME SYSTEM

Implement:

**Light**
**Dark**
**System**

Persist the user's choice.

Avoid flash-of-wrong-theme on load.

Use a proper theme provider if one already exists.

---

# 13. LIGHT MODE

Move away from the current flat beige appearance.

Use a sophisticated neutral palette.

Concept:

```text
Background      #F5F5F2
Surface         #FFFFFF
Elevated        #FAFAF7
Border          #E3E3DD
Primary text    #161817
Secondary       #646A65
Muted           #929790
```

Primary Forge accent:

```text
#D96B32
```

Use it sparingly.

---

# 14. DARK MODE

Dark mode must look **designed**, not inverted.

Concept:

```text
Background      #090B0C
Surface         #101315
Elevated        #171A1D
Hover           #1D2225
Border          #292E31
Primary text    #F4F5F1
Secondary       #A8ADA9
Muted           #737A76
Forge accent    #E2783A
```

Use elevation through surfaces and borders rather than giant shadows.

Every component must support dark mode:

* navbar
* sidebar
* cards
* buttons
* forms
* charts
* tables
* drawers
* modals
* tooltips
* loaders
* skeletons
* progress bars
* status badges

No accidental white blocks.

---

# 15. THEME TOGGLE ANIMATION

Make the theme toggle feel premium.

Example:

Sun:

```text
☀
```

transition:

```text
☀ → ◐ → ☾
```

Do not literally use these characters if icon components already exist.

Use proper icons.

Animate:

* rotation
* opacity
* scale

Keep it around 200–300ms.

---

# 16. JOB CARDS — MAKE THEM FEEL PREMIUM

The current cards are the weakest visual element.

Redesign `JobCard`.

They should feel like **case files / workspaces**.

Example structure:

```text
┌────────────────────────────────────────────┐
│                                            │
│  Q4                              ● OPEN    │
│  Upgrade / Replacement                    │
│                                            │
│  Quote                                     │
│                                            │
│  Questions                                 │
│  2 / 6 complete                 33%        │
│  ━━━━━━━━━━━━━░░░░░░░░                     │
│                                            │
│  1 source    2 issues       2d ago         │
│                                            │
│  Resume questions                    →    │
│                                            │
└────────────────────────────────────────────┘
```

Make the job name dominant.

Metadata should be quieter.

Status should be visually meaningful.

CTA should be obvious.

---

# 17. JOB CARD ANIMATION

On hover:

* card moves up 2px
* border subtly changes
* CTA arrow moves 3–4px
* background transitions
* shadow becomes slightly stronger
* internal metadata becomes slightly more prominent

On click:

* tiny pressed state
* immediate loading state

Use 150–200ms transitions.

Do NOT aggressively scale the entire card.

---

# 18. JOB CARD ENTRY ANIMATION

When Jobs Hub loads:

Cards should enter subtly.

For example:

```text
card 1 → 0ms
card 2 → 40ms
card 3 → 80ms
card 4 → 120ms
```

Use a tiny stagger.

Maximum stagger should remain short.

Do not make the user wait for animation before interacting.

---

# 19. BUTTONS

Completely improve buttons.

Every button needs:

```text
idle
hover
active
focus
loading
disabled
success
error
```

Primary buttons:

* strong Forge accent
* subtle hover elevation
* tiny arrow movement
* smooth color transition

Secondary buttons:

* neutral surface
* clear border
* subtle hover background

Danger buttons:

* reserved for destructive actions
* no excessive red

---

# 20. BUTTON LOADER

When an operation takes time:

BEFORE:

```text
Print report
```

AFTER CLICK:

```text
◌ Generating report...
```

The button should:

* remain same width
* prevent duplicate clicks
* show spinner
* remain visually active
* restore when finished

Never let the button look dead.

---

# 21. BEAUTIFUL LOADING SYSTEM

This is REQUIRED.

Build reusable components:

```text
GlobalProgressBar
PageLoader
SectionLoader
ButtonLoader
InlineLoader
Skeleton
CardSkeleton
DashboardSkeleton
ChartSkeleton
TableSkeleton
UploadLoader
GenerationLoader
```

Use them consistently.

---

# 22. DO NOT USE BORING SPINNERS EVERYWHERE

Different loading situations should have different feedback.

### Navigation

Top progress bar.

### Page

Skeleton.

### Button

Inline spinner.

### Dashboard

Content skeleton.

### Upload

Progress indicator if actual progress is available.

### Report generation

Dedicated generation state.

### Small inline operation

Tiny inline loader.

The interface should feel intelligent.

---

# 23. REPORT GENERATION LOADER

This deserves special treatment.

When the user presses:

**Print Report**

show:

```text
Generating report

Preparing verified data
        ↓
Building report
        ↓
Running QA
        ↓
Preparing download
```

IMPORTANT:

Only show stages that correspond to real backend operations.

If the backend only provides one operation, don't fake stages.

In that case:

```text
Generating report

ForgeData is validating the report
and preparing the artifact.
```

Use a subtle animated indicator.

---

# 24. UPLOAD LOADER

For evidence uploads:

```text
Uploading source

████████████████░░░░ 78%

datasheet.pdf
```

Only show actual percentage if available.

Otherwise:

```text
Uploading datasheet.pdf
◌ Processing source...
```

After completion:

```text
✓ Source added
```

Use a small success transition.

---

# 25. SUCCESS ANIMATIONS

When an async action succeeds:

Use subtle confirmation.

Example:

```text
✓ Saved
```

with:

* opacity
* scale
* checkmark animation

Do not use giant celebration effects.

---

# 26. ERROR ANIMATIONS

Errors should be noticeable but professional.

Example:

```text
⚠ Unable to generate report
Try again
```

Use a tiny shake only if appropriate.

Do not shake the entire page.

---

# 27. SKELETON DESIGN

Skeletons should match actual UI geometry.

Jobs:

```text
██████████
██████
██████████████████
████████░░░░░░░░░
```

Dashboard:

* summary block
* metric skeleton
* chart skeleton
* evidence skeleton

Use subtle shimmer.

Dark mode should have its own shimmer colors.

Respect:

`prefers-reduced-motion`.

---

# 28. PAGE TRANSITION SYSTEM

Create a reusable page transition wrapper.

Example conceptual behavior:

```text
opacity: 0 → 1
translateY: 6px → 0
```

Exit should be extremely short.

Do not make navigation feel slower.

The user should barely notice the animation.

---

# 29. WORKFLOW STEPPER ANIMATION

The workflow stepper should visually communicate progress.

Example:

```text
✓ Setup ─── ✓ Questions ─── ● Evidence ─── ○ Review ─── ○ Report
```

When moving from Questions → Evidence:

* previous step checkmark appears
* progress line animates
* active step highlights
* new content fades/slides in

This should become one of the signature interactions of ForgeData.

---

# 30. PROGRESS LINE

Instead of a static stepper line, use an animated progress line.

The completed portion should transition smoothly.

Example:

```text
●━━━━━━━━●━━━━━━━━○━━━━━━━━○
```

Completed portion uses Forge accent.

Do not overanimate.

---

# 31. FILTER/TAB ANIMATIONS

For:

```text
All
Open
Generated
Blocked
```

add an animated active indicator.

Instead of jumping:

```text
All
```

the underline/background should smoothly move to the selected filter.

Keep it subtle.

---

# 32. DRAWER ANIMATIONS

Context menu:

* backdrop fade
* drawer slides from right
* content stagger/fade
* close smoothly

Review modal:

* backdrop fade
* modal slight scale/translate
* focus handling

Mobile menu:

* slide from left
* backdrop fade

---

# 33. EVIDENCE UI

Make evidence feel like the core product.

For verified information:

```text
Maximum Pressure

285 PSI

✓ Verified

Manufacturer Datasheet
Page 12
```

For conflicts:

```text
Maximum Pressure

285 PSI     287 PSI

⚠ Conflict

2 sources disagree
```

For unverified:

```text
Maximum Pressure

Not established

○ No supporting evidence
```

Use animation when verification status changes.

---

# 34. DASHBOARD

The report dashboard should feel like the reward at the end of the workflow.

Do not make every section identical cards.

Create visual hierarchy:

```text
REPORT
Job name
Status

Executive summary

────────────────────────

Evidence Health        Verification

large metric            status

────────────────────────

Evidence Coverage

chart

────────────────────────

Review / Gaps

────────────────────────

QA
```

Use animated numbers ONLY where meaningful.

Charts should enter smoothly.

Do not overanimate.

---

# 35. MICRO-INTERACTION RULE

Every interaction should answer one question:

> "What happened when I clicked?"

Examples:

Click:

**Start new job**

→ button responds immediately.

Click:

**Open job**

→ loading state + transition.

Click:

**Save**

→ saving → saved.

Click:

**Print**

→ generating → ready.

Click:

**Delete**

→ confirmation → deleting → removed.

Click:

**Theme**

→ animated transition.

This is the standard.

---

# 36. NO FAKE PROGRESS

Absolutely do not fabricate:

* percentages
* backend stages
* upload progress
* generation progress
* fake completion

Only show real progress.

For unknown duration:

Use an indeterminate loader.

---

# 37. PERFORMANCE MUST NOT REGRESS

The previous task improved responsiveness.

Do NOT sacrifice that.

Animations must be GPU-friendly where possible.

Prefer:

```text
transform
opacity
```

Avoid animating:

```text
width
height
top
left
box-shadow heavily
```

Do not create expensive re-renders.

Do not animate huge DOM trees.

Do not add enormous libraries for tiny animations.

---

# 38. ACCESSIBILITY

Every animation must respect:

```css
prefers-reduced-motion
```

Users who disable motion should get:

* instant transitions
* no shimmer
* no unnecessary animation

Maintain keyboard accessibility.

Focus states must remain visible.

---

# 39. RESPONSIVE

Desktop:

* polished sidebar
* full navbar
* 3-column job cards

Tablet:

* 2-column cards
* compact navigation

Mobile:

* drawer navigation
* compact header
* 1-column cards
* mobile stepper/progress
* full-width context drawer

No overflow.

---

# 40. FINAL VISUAL TARGET

The final ForgeData interface should feel like:

```text
                  FORGEDATA
       Evidence intelligence platform

    ┌─────────────────────────────────────┐
    │  Jobs                                │
    │                                      │
    │  Your active evidence workflows      │
    │                                      │
    │  ┌───────────┐  ┌───────────┐       │
    │  │ Job       │  │ Job       │       │
    │  │           │  │           │       │
    │  │ progress  │  │ progress  │       │
    │  │           │  │           │       │
    │  │ Resume →  │  │ Report →  │       │
    │  └───────────┘  └───────────┘       │
    │                                      │
    └─────────────────────────────────────┘
```

But with:

* excellent typography
* beautiful spacing
* refined colors
* responsive hover states
* smooth transitions
* animated workflow
* beautiful loading
* polished navbar
* excellent dark mode
* clear evidence states

---

# 41. DO NOT OVERDESIGN

This is still a productivity application.

Avoid:

* huge hero sections
* excessive gradients
* floating blobs
* excessive glassmorphism
* 3D effects
* constant animation
* giant shadows
* excessive rounded pills

The goal is:

**Premium software, not a flashy portfolio.**

---

# 42. ACTUALLY IMPLEMENT IT

Do not stop at analysis.

Start by inspecting:

```text
package.json
app/
components/
lib/
hooks/
globals.css
tailwind config / CSS tokens
theme provider
```

Then implement the redesign.

Reuse existing components where sensible.

Refactor shared UI components if necessary.

Do not destroy existing working functionality.

---

# 43. VALIDATE EVERYTHING

After implementation run:

```bash
npm run typecheck
npm run lint
npm run build
```

Fix all errors.

Then manually verify:

* Jobs Hub
* Open Job
* New Job
* Questions
* Evidence
* Review
* Dashboard
* Print
* Download
* Upload
* Delete
* Theme switching
* Sidebar
* Navbar
* Mobile navigation
* Page transitions
* Loading states

---

# FINAL REQUIREMENT

**Do not just tell me what should be changed.**

**Make the changes in the repository now.**

The result should be dramatically more polished than the current screenshot.

The most important visible improvements are:

1. **Beautiful navbar**
2. **Premium sidebar**
3. **Light + dark + system themes**
4. **Smooth page transitions**
5. **Animated workflow stepper**
6. **Global top loading bar**
7. **Professional skeleton loaders**
8. **Button loading states**
9. **Upload/generation loaders**
10. **Card hover animations**
11. **Filter/tab animations**
12. **Drawer/modal transitions**
13. **Better typography**
14. **Better color palette**
15. **Better spacing**
16. **Better status indicators**
17. **Better empty/error/success states**
18. **Responsive mobile navigation**
19. **Reduced-motion accessibility**
20. **No regression in performance**

The final product should make a hackathon judge think:

> **"This isn't just a technically strong project. They actually built a polished product."**

Now inspect the existing codebase and **implement the complete transformation.**
