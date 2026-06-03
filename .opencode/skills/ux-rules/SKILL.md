---
name: ux-rules
description: Apply Vercel-inspired UX guidelines for clean, accessible, and performant web interfaces. Use when designing layouts, navigation, and user flows.
license: MIT
compatibility: opencode
metadata:
  audience: developers
  category: design
---

## Vercel-Inspired UX Guidelines

### Navigation & Information Architecture
- **Flat hierarchy**: Prefer broad, shallow navigation over deep nesting. Users should reach any page in ≤3 clicks.
- **Clear top-level paths**: Every major section gets a top-level nav item. Avoid hamburger menus for core navigation.
- **Breadth over depth**: When content grows, expand horizontally (tabs, sections) not vertically (nested pages).
- **Persistent search**: Always accessible (Cmd+K or visible search bar) for content-heavy apps.

### Page Layout Principles
- **Hero-first landing**: Clear value proposition above the fold, with a single primary CTA.
- **Z-pattern / F-pattern**: Layout content to match natural reading patterns (left-to-right, top-to-bottom).
- **Sticky headers**: Navigation stays accessible on scroll — but collapses or shrinks to save vertical space.
- **Footer as safety net**: Include expanded navigation, social proof, and trust signals (security, privacy links).

### Typography & Readability
- **System font stack**: `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif` as default.
- **Modular scale**: Use a consistent type scale (1.25 ratio): 12/14/16/20/24/32/40/48px.
- **Max line length**: 600-700px for body text — anything longer harms readability.
- **Responsive type**: Scale headings down on mobile (e.g., h1 = 32px mobile / 48px desktop).

### Color & Contrast
- **Single accent color**: Pick one brand color, use it sparingly for interactive elements and highlights.
- **Neutral foundation**: 90%+ of the UI should be neutral tones (grays, off-whites) — color draws attention.
- **Semantic color discipline**: Red = error/destructive, green = success, amber = warning, blue = info. Never deviate.
- **WCAG AAA preferred**: Target 7:1 contrast for body text, not just AA 4.5:1.

### Responsive & Mobile
- **Mobile-first CSS**: Base styles are mobile, `@media(min-width: ...)` enhances for larger screens.
- **Breakpoints**: 640px (sm), 768px (md), 1024px (lg), 1280px (xl), 1536px (2xl).
- **Touch-friendly**: Minimum 44x44px tap targets (WCAG 2.5.8). Space touch targets 8px apart minimum.
- **No horizontal scroll**: Everything must fit within the viewport width at all breakpoints.

### Loading & Performance UX
- **Instant navigation**: Use router prefetching + streaming to make page transitions feel instant.
- **Skeleton screens**: Show content structure immediately, fill in progressively — never blank white flashes.
- **Optimistic UI**: Assume success for mutations, update the UI instantly, rollback on error.
- **Progress indicators**: For operations >1s, show determinate progress. For <1s, a brief spinner is fine.

### Accessibility Baseline
- **Skip to content**: First focusable element on every page.
- **Focus management**: After navigation, move focus to the new page heading (not top of page).
- **Reduced motion**: Respect `prefers-reduced-motion` — replace animations with cross-fades or eliminate.
- **Screen reader announcements**: Use `aria-live="polite"` for dynamic content updates.
- **Error announcements**: Use `aria-live="assertive"` for form errors — never just change border color.

### Form Design
- **Single column**: Multi-column forms reduce completion rates. One field per row.
- **Floating labels**: Labels animate into the border on focus — saves space while remaining accessible.
- **Smart defaults**: Pre-select the most common option. Auto-detect locale, timezone, currency.
- **Progressive disclosure**: Show advanced options only when needed. "Add another" over showing all fields.
- **Error placement**: Show inline error below the field, not in a toast or at the top of the form.

### Microcopy
- **Action-oriented buttons**: "Create workspace" not "Submit". "Save changes" not "OK".
- **Human error messages**: "This email looks unusual — double-check it" not "Invalid email format".
- **Empty states**: "No projects yet. Create your first project →" not "No results".
- **Confirmation**: "Delete 3 files?" with destructive button in red, not "Are you sure?"

### Data Display
- **Tables**: Sortable columns, sticky header, row hover highlight, optional striped rows.
- **Lists vs Tables**: Lists for 3-5 attributes, tables for 6+ or when comparison matters.
- **Pagination**: Show total count + page X of Y. Prefer "Load more" for content feeds.
- **Infinite scroll**: Only for social feeds or activity streams, not for data tables or search results.
