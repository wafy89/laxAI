---
name: design-core
description: Implement Anthropic-inspired frontend design patterns for modern, clean aesthetics. Use when designing UI components, layouts, or visual styles.
license: MIT
compatibility: opencode
metadata:
  audience: developers
  category: design
---

## Anthropic Frontend Design Principles

### Visual Aesthetics
- **Clean minimalism**: Ruthlessly eliminate visual clutter. Every element must earn its place.
- **Subtle sophistication**: Use refined borders (1px, low-opacity), soft shadows, and muted backgrounds rather than heavy strokes or flat surfaces.
- **Generous whitespace**: Prioritize breathing room over density. Content should feel airy, not cramped.
- **Refined color palette**: Start with an off-white/cream background (`#faf9f7`-esque), warm neutrals for text (`#3a3a3a` not pure black), and a single accent color used sparingly.
- **Border radius**: Use a consistent, moderately rounded corner treatment (8-12px for cards, 6-8px for buttons).

### Typography
- **Single typeface family**: One high-quality sans-serif (e.g., Inter, SF Pro, or system-ui) for all UI text.
- **Gentle hierarchy**: Use weight and size subtly — avoid extreme size jumps. 400/500/600 weights carry the hierarchy.
- **Letter-spacing**: Add subtle tracking (`-0.01em` to `0.01em`) for headings to refine proportions.
- **Line height**: Generous leading (1.5-1.6 for body, 1.2-1.3 for headings) improves vertical rhythm.

### Layout & Composition
- **Asymmetric balance**: Avoid perfectly symmetrical layouts where possible. Offset content for visual interest.
- **Content-first**: Design around the content, not the container. Let text and media dictate layout.
- **Vertical rhythm**: Consistent spacing intervals create a predictable reading cadence.
- **Framing**: Use negative space to frame important content — isolation signals importance.

### Interaction Design
- **Subtle micro-interactions**: 150-200ms transitions with gentle easing (`cubic-bezier(0.4, 0, 0.2, 1)`).
- **Hover states**: Use subtle background shifts or gentle scale transforms (1.02) rather than color flashes.
- **Focus states**: Soft glow or ring styles over outlines — maintain accessibility without visual harshness.
- **Muted feedback**: Success/error states should be calm and informative, not alarming.

### Component Styling Patterns
- **Cards**: White/light background, subtle border, 12px radius, 24px internal padding, soft shadow on hover.
- **Buttons**: Pill or moderate radius, clear hierarchy (primary filled, secondary outlined, tertiary ghost).
- **Inputs**: Minimal borders (1px), focus state with subtle ring, placeholder text in muted tone.
- **Navigation**: Low-contrast links, active indicator via subtle underline or dot, never heavy backgrounds.
- **Dialogs/Modals**: Centered, large padding, overlay at 50-60% opacity, smooth fade+scale entrance.

### Dark Mode
- **True dark**: `#1a1a1a` or `#1c1c1e` background, not pure black.
- **Elevation via brightness**: Raise elements with lighter backgrounds, not shadows (which don't work in dark mode).
- **Reduced contrast**: Dark mode should have slightly lower contrast ratios than light mode to reduce eye strain.
- **Accent adaptation**: Brighten accents slightly in dark mode for the same perceived intensity.

### Visual Polish Checklist
- [ ] Consistent rounding radius across all interactive elements
- [ ] No harsh color combinations — test in grayscale for contrast
- [ ] All transitions feel cohesive (same duration/easing family)
- [ ] Empty states are thoughtfully designed, not an afterthought
- [ ] Error states are informative but not alarmist
- [ ] Focus states visible and aesthetically integrated
- [ ] No layout shift on dynamic content load
