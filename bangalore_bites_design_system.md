---
name: "Bangalore Bites"
description: "Warm, calm, high-contrast dark design system for an AI-powered local restaurant recommender in Bangalore."
---

## Overview

Bangalore Bites is a calm, trustworthy local dining guide for Bangalore, India. The interface avoids flashy food-delivery clutter, food photography, and aggressive promotions, focusing instead on quiet clarity, readable typography, and honest AI-assisted recommendations.

The design pairs a near-black charcoal canvas with slightly lighter slate cards, crisp 1px borders, and a single warm saffron-amber accent. Every interactive control maintains clear focus outlines and WCAG AA contrast.

## Colors

The palette anchors on near-black charcoal for the page background and elevated slate surfaces for cards and inputs, separated by subtle 1px borders. A single warm saffron-amber accent highlights primary actions, selected filter chips, and star ratings. Muted status colors communicate info, warnings, near-match notices, and success without visual noise.

```yaml
colors:
  background: "#0F1115"
  on-background: "#E8EAED"
  surface: "#181B22"
  surface-elevated: "#1F232C"
  on-surface: "#E8EAED"
  on-surface-muted: "#9AA0A6"
  outline: "#2A2F3A"
  outline-focus: "#F5A524"
  primary: "#F5A524"
  on-primary: "#0F1115"
  primary-container: "#2A1800"
  on-primary-container: "#FFDDB5"
  info: "#5B9DFF"
  on-info: "#0F1115"
  info-container: "#0E1C33"
  on-info-container: "#D6E3FF"
  warning: "#F5A524"
  on-warning: "#0F1115"
  warning-container: "#2A1800"
  on-warning-container: "#FFDDB5"
  near-match: "#FF8A4C"
  on-near-match: "#0F1115"
  near-match-container: "#351000"
  on-near-match-container: "#FFDBCB"
  success: "#34D399"
  on-success: "#0F1115"
  success-container: "#002114"
  on-success-container: "#68FCBF"
```

## Typography

**Inter** is used across all headings, body copy, and UI labels for clean legibility on dark surfaces, with `tabular-nums` on ratings, vote counts, and rupee estimates.

```yaml
typography:
  headline-lg:
    fontFamily: "Inter"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 32px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Inter"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: -0.2px
  title-lg:
    fontFamily: "Inter"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: -0.1px
  title-md:
    fontFamily: "Inter"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Inter"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 21px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
    letterSpacing: 0px
  label-md:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.1px
  label-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.2px
```

## Layout & Spacing

Desktop uses a centered max-width container (`1200px`) with a slim top bar and a 40% / 60% two-column split (search panel on the left, results area on the right). Mobile (`375px`–`390px`) stacks into a single full-width column with the search panel above results and generous touch targets. Spacing follows a strict 4px/8px grid.

```yaml
spacing:
  xs: 4px
  sm: 8px
  md: 12px
  lg: 16px
  xl: 24px
  2xl: 32px
  3xl: 48px
```

## Elevation & Depth

Surfaces rely on tonal contrast (`#0F1115` canvas to `#181B22` cards) paired with crisp `1px` borders (`#2A2F3A`) and soft, low-opacity ambient shadows (`0 8px 24px rgba(0, 0, 0, 0.35)`). Focus states use a clear `2px` saffron-amber outline (`#F5A524`) with a `2px` offset so keyboard navigation is unmistakable.

## Shapes

Cards, form inputs, and notice banners use `12px` rounded corners (`DEFAULT` / `md`) for a friendly, approachable geometry. Chips and rank badges use pill/circle radii (`full`), while smaller inner controls such as segmented buttons and checkboxes use `8px` (`sm`).

```yaml
rounded:
  sm: 8px
  DEFAULT: 12px
  md: 12px
  lg: 16px
  full: 9999px
```

## Motion & Micro-interaction

Transitions are quiet and responsive. Hover and focus state changes settle in `150ms` with `ease-out`. Skeleton loading placeholders use a gentle opacity pulse rather than jarring movement, and all animations respect `prefers-reduced-motion`.

```yaml
motion:
  state-change:
    duration: 150ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 220ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

Copy is warm, concise, and grounded—like a knowledgeable Bangalore local giving honest dining advice. Use sentence case across headings, labels, and buttons. Avoid hype, exclamation marks, or delivery-app urgency. Empty, no-match, and fallback states explain clearly what happened and offer a calm, practical next step.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Banner** → `@components/banner.html` — `banner-info`, `banner-with-action`, `banner-dismissible`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Chip** → `@components/chip.html` — `chip-action`, `chip-input`, `chip-with-icon`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
