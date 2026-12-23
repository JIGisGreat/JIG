---
id: themes
name: Themes
description: "Make or change a theme, a whole look for JIG's window or a deck's slides: its colours on the light and dark sides, the palettes behind them, its corners, spacing, type sizes and fonts, and each kind of control's colours. Use whenever the user asks for a theme, a colour scheme or a look (\"a dark green theme\", \"make Slate's accent orange\", \"rounder buttons\", \"my company's colours\"), or to change one of theirs, even if they don't say \"theme\"."
author: JIG
license: CC0-1.0
catalogue: 2bf6b4d4-bf25-44b8-b577-79f93b084107
tools:
  - "node:themes.list"
  - "node:themes.get"
  - "node:themes.create"
  - "node:themes.update"
  - "node:fonts.list"
---

# Themes

A **theme** is a whole look, as Blender's Themes are: the design system's colours on both sides, light and dark, the palettes they're drawn from, its tokens (corners, spacing, type, borders, fonts, shadows) and each kind of control's own colours. It sets only what differs from **JIG Default**, the design system as it is; everything else follows JIG Default. Loading this skill lent you five tools: List Themes, Get Theme, Create Theme, Update Theme and List Fonts.

JIG ships five, read only: JIG Default (`theme:jig-default`), JIG Classic (JIG Default's look before 0.5), High Contrast, Slate and Warm. Nobody changes one, you included: make a copy (Create Theme with From) and change that.

## Making one

1. **Create Theme** with a Name and a Description of the look, and From set to a built-in theme's key when the user wants one changed ("Slate with an orange accent"), else empty. It gives the theme's key (`theme:…`).
2. **Update Theme** with its key and Changes, an object of the sections to set: `{"palettes": {...}, "light": {...}, "dark": {...}, "tokens": {...}}`. A section's keys are set over what it has; a key's `null` puts it back to JIG Default's.
3. Say its name, and how it's used: the user picks the window's theme in **Preferences › Themes** (you can't), and opens it in the Theme Editor to see it and change it by hand. A Layout is given one by Update Layout's Theme and Side (the Layouts skill).

## Palettes first

Most of a look is its palettes: each role's colours are a palette's eleven shades, 50 (lightest) to 950 (darkest), so setting a palette changes every colour drawn from that role on both sides at once, in proportion. Start there, and set single colours only for what palettes can't do.

| Role | JIG Default | What it colours |
|---|---|---|
| `primary` | `blue` | Selection, primary buttons, focus and links |
| `accent` | `orange` | Running nodes and highlights |
| `success`, `info`, `warning`, `error` | `emerald`, `sky`, `amber`, `rose` | What finished, information, warnings, errors |
| `neutral` | `mist` | The greys: text, backgrounds and borders |

Palettes are `amber`, `blue`, `cyan`, `emerald`, `fuchsia`, `green`, `grey`, `indigo`, `lime`, `mauve`, `mist`, `neutral`, `olive`, `orange`, `pink`, `purple`, `red`, `rose`, `sky`, `slate`, `stone`, `taupe`, `teal`, `violet`, `yellow` and `zinc`. A cool or warm grey for `neutral` (`slate`, `zinc`, `stone`, `mauve`, `olive`, `mist`, `taupe`) tints the whole window; the `neutral` palette is greys without a tint.

## Colours

A colour is set for each side, under `light` and `dark`. When you set one on one side, set it on the other too, unless JIG Default's suits that side. A value is one of:

- **A shade:** a palette's or a role's name and a step, `slate-300` or `primary-600`: 50, 100 to 900 by hundreds, and 950; `neutral` has 0 (white) and 1000 (black) too. A role's shade follows its palette, so prefer it.
- **A shade at an opacity**, 0 to 100, after a slash: `neutral-900/50`.
- **Any colour** as hex, `#RRGGBB` or `#RRGGBBAA`, for the user's own colours ("our brand's #0B6E79").

The colours, by key:

- **Primary and accent:** `primary`, `primary-subtle`, `accent`, `accent-subtle`.
- **Text:** `text-primary`, `text-secondary`, `text-tertiary`, `text-on-primary` (on a primary button), `text-input`, `text-inverse`, `text-link`, `text-link-hover`, `text-link-visited`, `text-disabled`.
- **Backgrounds:** `bg-base` (the window's and a page's ground), `bg-subtle`, `bg-surface` (panels and fields), `bg-surface-raised` (cards, menus), `bg-inverse`, `bg-overlay` (behind a dialog), `bg-shadow` (shadows' colour).
- **Borders:** `border-default`, `border-hover`, `border-strong`, `border-focus`, `border-error`.
- **States:** `state-hover`, `state-pressed`, `state-selected`, `state-highlight`, `state-focus-ring`, `state-disabled-bg`, `state-disabled-text`, `state-skeleton`.
- **Feedback,** each its icon's and badge's, its ground (`-subtle`) and its message's text (`-text`): `feedback-error`, `feedback-error-subtle`, `feedback-error-text`, `feedback-info`, `feedback-info-subtle`, `feedback-info-text`, `feedback-success`, `feedback-success-subtle`, `feedback-success-text`, `feedback-warning`, `feedback-warning-subtle`, `feedback-warning-text`, `feedback-undetermined`, `feedback-undetermined-subtle`, `feedback-undetermined-text`; and `star`, a rating's.
- **Charts:** the series' colours in order, `chart-1`, `chart-2`, `chart-3`, `chart-4`, `chart-5`, `chart-6`, `chart-7`, `chart-8`, and a scale's ends, `chart-low` and `chart-high`.

**Text must be readable on its ground**, at least 4.5 to 1: dark text on a light ground, light on a dark. On the light side, JIG Default's text on the primary is dark, `neutral-950`, which a light or middling primary (blue, amber, yellow, lime, a light hex) needs; a dark one (indigo, violet, a dark hex) needs light text, `"text-on-primary": "neutral-0"`, as JIG Classic sets. The Theme Editor warns the user about each text colour that falls short, so check yours before you say it's done.

## Tokens

Under `tokens`, the same on both sides:

- **Scales:** `radius-base` (the small corner radius, in rem, JIG Default 0.25; 0 is square, 0.5 is round), `space-base` (the medium space, in rem, 1: smaller is denser), `font-size-base` (body text, in rem, 1), each with a `-factor`, the ratio of each step to the one before (1.067 to 1.618; JIG Default 1.333, 1.25 and 1.25).
- **Borders:** `border-width-sm`, `border-width-md`, `border-width-lg`, in pixels (1, 2 and 4).
- **Fonts:** `font-family-body`, `font-family-display` (headings), `font-family-mono` (code) and `font-family-quote`, each a list of names tried in order: `["Inter", "Tahoma"]`. List Fonts gives the fonts added to JIG, by name; otherwise name fonts most computers have (Georgia, Verdana, Tahoma, Trebuchet MS, Courier New), and end with one of those.
- **Shadows:** `shadow-xs`, `shadow-sm`, `shadow-md`, `shadow-lg`, `shadow-xl`, `shadow-2xl` and `shadow-inner`, each `{"x", "y", "blur", "spread"}` in pixels, those left out 0.

## Kinds of control

Each kind of control has colours of its own, under `light` and `dark` as `<kind>-<part>`, and its corners' **roundness** under `tokens` as `<kind>-roundness`, 0 (square) to 4, JIG Default 1. Their colours follow the theme's own until set, so set them only to set a kind apart ("outlined fields", "green primary buttons"). A part's value may also be another colour followed, `@bg-surface` or `@primary/45`, which changes as that colour does.

Parts are `outline`, `inner` (its fill), `inner-selected` (on, chosen or selected), `item` (a check mark, a thumb, a bar's fill), `text` and `text-selected`; a part a kind hasn't is refused. Each kind's:

| Kind | Parts |
|---|---|
| `button`, `segmented` | outline, inner, inner-selected, text, text-selected |
| `button-primary`, `field`, `pulldown`, `box` (cards), `menu`, `tag` | outline, inner, text |
| `button-tool` (headers' and toolbars'), `tooltip` | inner, text |
| `number` | outline, inner, item, text |
| `checkbox` | outline, inner, inner-selected, item, text |
| `radio`, `pie` (pie menus) | outline, inner, inner-selected, item, text, text-selected |
| `switch` | inner, inner-selected, item, text |
| `slider`, `progress`, `compact` (every compact control) | inner, item, text |
| `menu-item` | inner, inner-selected, item, text, text-selected |
| `list-item`, `tab` | inner, inner-selected, text, text-selected |
| `scrollbar` (no roundness) | inner, item |

## Changing one

Get Theme first: it gives what the theme sets, only what differs from JIG Default. Then Update Theme with only the keys that change. A built-in theme is refused: Create Theme with it as From, then change the copy, and tell the user to pick the copy. A key JIG doesn't know or a value it can't read is refused, naming it: fix that one and send it again.

## An example

A dark green theme with warm greys and rounder corners, its primary light enough on the dark side to read:

```json
{
  "palettes": {"primary": "emerald", "accent": "amber", "neutral": "stone"},
  "light": {"text-link": "primary-700"},
  "dark": {"bg-base": "stone-950", "bg-surface": "stone-900", "primary": "primary-400", "text-on-primary": "neutral-950", "text-link": "primary-300"},
  "tokens": {"radius-base": 0.375, "button-roundness": 2}
}
```
