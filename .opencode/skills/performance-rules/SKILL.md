---
name: performance-rules
description: Apply Vercel and React performance best practices for fast, optimized frontends. Use when optimizing components, data fetching, or build configuration.
license: MIT
compatibility: opencode
metadata:
  audience: developers
  category: performance
---

## Vercel & React Performance Best Practices

### Rendering Strategy
- **Server Components by default**: Every component is a Server Component unless it needs interactivity (`use client`, event handlers, hooks).
- **Streaming**: Wrap slower data-dependent sections in `<Suspense>` boundaries to stream HTML as data resolves.
- **Partial Prerendering (PPR)**: Use for pages with static shell + dynamic content (e.g., dashboard with live data).
- **Static Generation where possible**: Static paths with `generateStaticParams` for content that doesn't change per-request.

### Data Fetching Patterns
- **Co-locate data fetching**: Fetch data in the component that needs it — avoid prop drilling fetched data through layers.
- **Parallel data fetching**: Use `Promise.all()` for independent requests — never sequential `await` chains.
- **Deduplicate requests**: Next.js `fetch()` auto-deduplicates — prefer it over raw fetch or external libraries.
- **Revalidation**: Use `next.revalidate` or `revalidateTag` for ISR. Avoid `revalidatePath` in hot paths.
- **Streaming with `use`**: In React 19+, use the `use()` hook inside Suspense for streaming data on the client.

### Bundle Optimization
- **Tree shaking**: Import directly from subpaths (`import { Button } from 'components/ui/button'`) not barrel files.
- **Dynamic imports**: Use `next/dynamic` for heavy components below the fold, modals, or rarely-used features.
- **Lodash/etc.**: Import specific functions only (`import debounce from 'lodash/debounce'`).
- **Library audit**: Regularly check bundle with `@next/bundle-analyzer`. Remove unused dependencies.
- **date-fns over moment**: Prefer tree-shakeable date libraries (date-fns, dayjs) over moment.js.

### Image & Asset Optimization
- **next/image**: Always use for local and remote images — lazy loading, responsive sizes, WebP/AVIF by default.
- **Explicit dimensions**: Always set `width` and `height` on images to prevent Cumulative Layout Shift (CLS).
- **Priority above-fold**: Add `priority` to the largest above-fold image to skip lazy loading.
- **SVG for icons**: Inline SVGs or sprite sheets over font icons (no FOUT, smaller bundle).
- **Fonts**: Use `next/font` with `display=swap` and preload critical fonts. Subset for Latin-only usage.

### Component-Level Performance
- **`useMemo` / `useCallback` sparingly**: Only wrap expensive computations or reference-stable props for memoized children. Don't wrap everything.
- **`React.memo` sparingly**: Use only for components that render frequently with the same props (lists, chat messages). Profile first.
- **Virtualization**: Use `react-window` or `@tanstack/virtual` for lists >100 items. Never render 1000+ DOM nodes.
- **State colocation**: Keep state as close to where it's used as possible. Avoid lifting state "just in case".
- **Context splitting**: Split global context into separate providers (auth, theme, etc.) so updates don't re-render unrelated consumers.

### Network & Caching
- **HTTP caching**: Set `Cache-Control` headers on API routes. Use `stale-while-revalidate` for fresh + fast.
- **CDN edge**: Static assets (JS, CSS, images) should have immutable cache (`Cache-Control: public, max-age=31536000, immutable`).
- **Prefetching**: Use `<Link prefetch={true}>` for likely navigations. Prefetch data for the next likely page.
- **Route prefetching**: Next.js automatically prefetches links in viewport — ensure critical routes are linked visibly.

### Core Web Vitals Targets
- **LCP (Largest Contentful Paint)**: < 2.5s — optimize hero image, avoid render-blocking resources.
- **FID (First Input Delay) / INP**: < 100ms — code-split JS, avoid long tasks, break up heavy computation.
- **CLS (Cumulative Layout Shift)**: < 0.1 — set explicit sizes on all media, avoid inserting content above existing content.
- **TBT (Total Blocking Time)**: < 200ms — break up long tasks with `setTimeout` or `scheduler.yield()`.

### Build & Deploy
- **Selective building**: Use `output: 'standalone'` for Docker. Leverage build caching (turbo, Nx).
- **Environment variables**: Prefix public vars with `NEXT_PUBLIC_` — everything else stays server-only.
- **Middleware**: Keep middleware lean — blocking operations here delay every request. Avoid heavy computation or large imports.
- **Edge runtime**: Use `export const runtime = 'edge'` only for truly global, low-latency needs — not for database access.

### Monitoring
- **Web Vitals reporting**: Use `useReportWebVitals` to send Core Web Vitals to analytics.
- **Bundle analysis**: Run `ANALYZE=true` before major releases.
- **Error tracking**: Use `ErrorBoundary` with error reporting — every component boundary should catch gracefully.

### Checklist
- [ ] All images use `next/image` with explicit dimensions
- [ ] No barrel imports from UI library index files
- [ ] Dynamic imports for components not in initial viewport
- [ ] Suspense boundaries around data-fetching sections
- [ ] `useMemo`/`useCallback` only where profiler shows benefit
- [ ] No moment.js — use date-fns or dayjs
- [ ] Fonts loaded via `next/font`
