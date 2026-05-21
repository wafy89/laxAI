---
name: frontend-development
description: Build and maintain React/Next.js frontends with modern patterns, component architecture, state management, and testing
license: MIT
compatibility: opencode
metadata:
  audience: developers
  category: frontend
---

## Core Principles
- **Accessibility first**: All interactive elements must be keyboard accessible and have proper ARIA attributes
- **TypeScript everywhere**: Strongly type props, state, events, and API responses
- **Server Components by default** (Next.js App Router): Use client components only when interactivity is needed
- **Minimal dependencies**: Avoid bloated libraries — prefer native APIs and small, focused packages

## Component Architecture
1. **Composition over inheritance** — Favor small, composable components over large monolithic ones
2. **Presentational vs Container** — Separate data fetching (server components / hooks) from rendering
3. **Component naming** — Use PascalCase for components, camelCase for hooks/utilities; suffix pages with `Page` (e.g. `DashboardPage`)
4. **Single responsibility** — Each component does one thing; extract reusable UI into `components/ui/`
5. **File co-location** — Place tests, styles, and stories next to their component

## Project Structure
```
src/
├── app/          # Next.js App Router pages / layouts
├── components/   # Shared components
│   ├── ui/       # Primitives (Button, Input, Dialog, etc.)
│   └── feature/  # Domain-specific components
├── hooks/        # Custom React hooks
├── lib/          # Utilities, API clients, helpers
├── stores/       # State management (zustand, context)
└── types/        # Shared TypeScript types
```

## Styling
- **Tailwind CSS** as the default utility-first approach (use `cn()` helper for conditional classes)
- Extract repeated patterns into reusable components, not CSS classes
- Use CSS variables for theming (dark/light mode); avoid runtime theme providers
- Responsive design: mobile-first with Tailwind breakpoints (`sm:`, `md:`, `lg:`, `xl:`)

## State Management
- **URL state**: Search params, filters, pagination — put in the URL
- **Server state**: Use React Server Components or SWR/React Query for caching and revalidation
- **Client state**: zustand or React context for truly global client state (auth, theme)
- **Form state**: React Hook Form + zod for validation

## Data Fetching
- Server Components fetch data directly (no extra API layer needed on the same server)
- Client components use route handlers or RSC-embedded data passed via props
- Always handle loading, error, and empty states
- Use `Suspense` boundaries for streaming

## Performance
- Lazy load below-the-fold content with `next/dynamic` or React.lazy
- Memoize expensive computations with `useMemo` / `useCallback` (not every function)
- Optimize images with `next/image` or native lazy loading
- Avoid layout shifts — set explicit dimensions on media elements

## Testing
- **Vitest** for unit tests (hooks, utilities, pure logic)
- **Testing Library** for component tests (user-centric, not implementation details)
- **Playwright** for E2E tests (critical user journeys)
- Test behavior, not implementation — prefer `getByRole` over `getByTestId`

## API Integration
- Generate TypeScript types from OpenAPI specs using `openapi-typescript`
- Use a typed API client layer (`lib/api.ts`) wrapping `fetch` — never call fetch directly in components
- Handle auth tokens via HTTP-only cookies (set by the backend, automatically sent)

## Accessibility
- All images need `alt` text
- Forms need labels, error messages, and proper `aria-invalid`
- Interactive elements need visible focus indicators
- Color contrast must meet WCAG AA minimum (4.5:1 for normal text)
- Test with keyboard navigation before mouse/touch
