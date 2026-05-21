---
name: ui-ux
description: Design and implement accessible, responsive, and polished user interfaces following UX best practices and design systems
license: MIT
compatibility: opencode
metadata:
  audience: developers
  category: design
---

## Design Principles
- **Clarity over cleverness** — UI should be self-explanatory; avoid ambiguous icons, unintuitive gestures, or hidden interactions
- **Consistency** — Use established platform conventions; users should not wonder whether different words/colors/positions mean the same thing
- **Progressive disclosure** — Show essential actions first, tuck advanced options behind secondary interactions
- **Feedback every action** — Every user action gets immediate, clear feedback (loading, success, error, empty)

## Layout & Spacing
- Use a **4px or 8px baseline grid** for all spacing and sizing
- Establish a consistent rhythm: `space-y-4`, `gap-4` as defaults, vary by context
- Limit readable content width to ~60-80 characters (~640px) for paragraphs
- Use white space intentionally — breathing room improves scanability

## Typography
- **One typeface family** for UI (sans-serif), one optional for headings or code
- Font sizes: use a type scale between 1.25–1.333 (major second to perfect fourth)
- Line height: 1.5 for body text, 1.2 for headings
- Max line length 60-80 characters for readability

## Color
- **60-30-10 rule**: 60% neutral, 30% primary, 10% accent
- Never rely on color alone to convey information (add supporting text or icons)
- Provide dark mode via CSS variables (`--color-bg`, `--color-text`, etc.)
- Semantic colors: success (green), warning (amber), error (red), info (blue)
- Ensure WCAG AA contrast minimums: 4.5:1 normal text, 3:1 large text

## Responsive Design
- **Mobile-first** — design for smallest screen first, progressively enhance
- Breakpoints: sm (640px), md (768px), lg (1024px), xl (1280px), 2xl (1536px)
- Touch targets must be at least 44x44px (WCAG 2.5.8)
- Test on real devices, not just dev tools resize

## Accessibility (WCAG 2.2 AA minimum)
- All interactive elements focusable and operable via keyboard
- Focus order matches visual order
- Skip navigation link at top of every page
- Proper heading hierarchy (h1 > h2 > h3, never skip levels)
- `aria-expanded`, `aria-controls`, `aria-label` on interactive widgets
- Announce dynamic content changes with `aria-live` regions
- Test with VoiceOver/NVDA screen readers

## Interaction Design
- **Micro-interactions**: 150-300ms transitions for UI feedback, 300-500ms for page transitions
- Reduce motion preference: respect `prefers-reduced-motion` — use transforms/opacity only
- **Optimistic updates** for mutations where possible, with rollback on error
- Prevent double-submits: disable submit button after first click

## Forms & Input
- One column by default (multi-column forms reduce readability)
- Labels always visible (not placeholder-only — placeholder disappears on input)
- Inline validation on blur, not on every keystroke
- Show password requirements before the user finishes typing
- Confirm destructive actions with a second step (type name, check box)

## Loading & Empty States
- **Loading**: skeleton screens > spinners; show content structure progressively
- **Empty state**: illustration + message + clear call-to-action (not just "no results")
- **Error state**: human-readable message + suggested recovery action (retry button, check connection)
- **Edge case**: extremely long content (truncate with "show more"), very short content (don't over-style wrappers)

## Data Display
- Tables: sticky header, sortable columns, striped rows for scanability
- Lists: consistent actions on hover/focus, virtualization for 100+ items
- Charts: direct labels over legends, start y-axis at 0, provide data table fallback
- Pagination vs infinite scroll: pagination for search/discovery, infinite scroll for feeds

## Animations
- Duration: 100-200ms for small UI feedback, 300-500ms for larger transitions
- Easing: `cubic-bezier(0.4, 0, 0.2, 1)` for standard motion
- Use `transform` and `opacity` only (GPU-composited, no layout thrash)
- Respect `prefers-reduced-motion` — reduce, don't eliminate motion

## Design Tokens (when implementing a design system)
```
spacing:   { 0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24 }  (in multiples of 4px)
font-size: { xs, sm, base, lg, xl, 2xl, 3xl, 4xl, 5xl, 6xl }
colors:    { brand, neutral, success, warning, error, info } × { 50..900 }
radius:    { none, sm, md, lg, xl, full }
shadows:   { sm, md, lg, xl, 2xl }
```
