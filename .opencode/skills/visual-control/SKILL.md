---
name: visual-control
description: Fine-tune visual styles with a refined eye for detail — spacing, alignment, color harmony, and pixel-perfect polish.
license: MIT
compatibility: opencode
metadata:
  audience: developers
  category: design
---

## Taste Skill — Visual Fine-Tuning

### The Design Eye: What to Look For

#### Spacing & Alignment
- **Vertical rhythm**: Are all vertical gaps consistent? Content should land on a clear baseline grid.
- **Horizontal alignment**: Do elements that should share a left/right edge actually align? Check the pixel offset, not just "looks close".
- **Padding asymmetry**: Are card/button/section paddings equal on all sides? If intentionally asymmetric, is the intention clear?
- **Whitespace distribution**: Is the space between elements smaller than the space grouping them? Related items should be visually closer.

#### Typography Details
- **Optical alignment**: Does the first line of text align with the left edge of the container, or does it look inset/pushed? Punctuation at line start can create optical offset.
- **Widows & orphans**: Never leave a single word on its own line in a heading or paragraph. Use `text-wrap: balance` or manual breaks.
- **Line length**: Is the text block too wide (>70ch) or too narrow (<35ch) for comfortable reading?
- **Heading-to-body gap**: The space below a heading should be smaller than the space above it (heading bonds to its content).
- **Baseline alignment**: When text sits next to an icon or image, do their baselines align?

#### Color Harmony
- **Temperature check**: Are there warm and cool tones fighting each other? Stick to one temperature family unless intentionally contrasting.
- **Saturation discipline**: One saturated element per viewport. Everything else should be relatively desaturated.
- **Gray selection**: Are your grays truly neutral, or do they lean warm/cool? If using a warm brand, warm grays (`#5a5a5a` not `#5a5a5c`).
- **Contrast ratio gut check**: If a color combination looks "off" but passes contrast checks, the issue is usually hue or saturation, not lightness.
- **Hover/active states**: Do they maintain the same hue as the base color? Shift lightness/saturation only — never shift hue on hover.

#### Shadows & Depth
- **Layered shadows**: Use 2-3 shadow layers (ambient + direct light) for realistic depth, not a single flat shadow.
- **Shadow temperature**: Match shadow color to the light source — warm light = warm shadows (`rgba(0,0,0,0.08)` is cooler than `rgba(60,40,20,0.08)`).
- **Elevation consistency**: How many elevation levels do you have? Stick to 3 max (resting, hover, modal/dialog).

#### Border & Divider Finesse
- **Border weight**: Thinner is almost always better. 1px is the default. 2px only for active/focused states.
- **Border opacity**: `border-gray-200` is often too heavy — try `border-gray-100` or custom `rgba(0,0,0,0.06)`.
- **Divider placement**: Dividers should be the least prominent thing on the page. Faint, thin, and far from the content they separate.
- **Border radius consistency**: Are all cards 8px? All buttons 6px? Don't mix radii without a clear system.

#### Motion & Animation
- **Duration intuition**: 100ms feels instant, 200ms feels connected, 300ms feels deliberate, 500ms+ feels slow. Choose accordingly.
- **Easing intuition**: `ease-out` for entrances (decelerate), `ease-in-out` for transitions, never `ease-in` for entrances (feels sluggish).
- **Staggered animations**: Items entering a list should stagger by 30-50ms between each, not all at once.
- **Motion purpose**: Every animation should communicate something (spatial relationship, state change, attention guidance). No animation for its own sake.

### Common Polish Issues & Fixes

| Issue | Fix |
|-------|-----|
| Text feels dense | Increase line-height by 0.1-0.2 or add 4-8px more paragraph spacing |
| Card feels cheap | Add a thinner border and a subtler shadow — heavy borders look cheap |
| Page feels unbalanced | Check left/right padding symmetry and vertical section spacing |
| Colors feel muddy | Desaturate the background, add a tiny amount of the accent hue to neutrals |
| CTA doesn't pop | Add more padding (horizontal especially), increase border radius, use the brand color boldly |
| Layout feels "off" | Enable outlines on all elements — find the misaligned grid item |
| Icons don't fit | Check icon size relative to adjacent text (icons should match line-height, not font-size) |
| Too many colors | Remove every color that isn't neutral, brand, or semantic — if you can't, introduce a 3-color palette max |

### The Polish Process
1. **Zoom out** (50% zoom) — does the overall composition have rhythm and balance?
2. **Zoom in** (200% zoom) — check individual pixel alignment, border crispness, kerning.
3. **Grayscale test** — does the design work without color? If not, the layout needs work.
4. **Reduce motion** — test with `prefers-reduced-motion: reduce`. Does everything still make sense?
5. **Keyboard test** — tab through every interactive element. Are focus states visible and well-designed?
6. **Mobile test** — at 375px width, does anything break, overflow, or feel cramped?
7. **"Three second rule"** — does the page communicate its purpose within 3 seconds?
