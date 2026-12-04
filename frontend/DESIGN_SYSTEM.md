# Klass design system: Sage & Linen

Klass is the learner and researcher interface of the regex tutor study. Its direction is
warm minimalism with editorial typography: calm, credible, and focused on learning. This
file is the reference for anyone changing the frontend. Tokens live in
`src/styles/tokens.css`; components in `src/ui.jsx` and `src/styles/components.css`.

## Principles

1. **The conversation is the product.** On the tutor screen the transcript gets the room;
   everything else is quiet. Boldness is spent in one place: the submitted pattern with its
   row of test marks (the "specimen").
2. **Neutral first, sage sparingly.** Sage marks primary actions, the active item, selected
   options and progress. Headings, cards and most buttons stay neutral.
3. **Borders over shadows.** Panels are white on linen with a 1px rule. One raised shadow
   exists, for the sticky reply dock on phones and chart tooltips.
4. **Identical in every condition.** Nothing in the learner interface depends on the
   experimental condition. Copy never describes how the tutor will behave (asking or
   telling), because that differs between conditions.
5. **Motion answers actions only.** Hover and press states, the "tutor is writing" dots.
   No entrance or scroll animations. Everything respects `prefers-reduced-motion`.
6. **Light only.** Every participant sees the same screen; there is no dark theme.

## Colour

| Token | Hex | Use |
|---|---|---|
| `--linen` | #F5F5EF | App background |
| `--surface` | #FFFFFF | Panels, forms, inputs |
| `--ink` | #30352D | Headings and body text |
| `--stone` | #85877D | Spec secondary. Large text, icons and decoration only (3.3:1) |
| `--sage` | #71816B | Indicators: progress, selected borders, focus ring, active marks |
| `--sage-deep` | #5D7058 | Primary button fill, links (5.4:1 with white) |
| `--sage-pale` | #E8EDE4 | Selected and highlighted backgrounds |
| `--rule` | #E7E7DE | Dividers and panel borders |

Semantic pairs (background / text): success #E8F0E8 / #41634A, warning #F5EFDF / #7E6230,
error #F5E9E6 / #9B5147, information #E9EDF0 / #526B7A.

### Accessibility adjustments to the spec palette

Measured with the WCAG 2 contrast formula:

| Spec use | Problem | Adjustment |
|---|---|---|
| Secondary text #85877D | 3.3:1 on linen, below 4.5:1 for small text | Small secondary text uses `--text-2` #6E7067 (4.6:1 on linen, 5.0:1 on white). #85877D stays for icons and decoration |
| White on primary accent #71816B | 4.15:1 | Primary buttons use the spec hover colour #5D7058 as their fill (5.4:1). Hover/pressed use `--sage-ink` #4F5F4A. #71816B stays the accent for non-text marks (3:1 is enough there) |
| Warning text #896B35 on #F5EFDF | 4.3:1 | Darkened to #7E6230 (5.0:1) |
| Input borders #E7E7DE | 1.2:1 on white; controls need 3:1 | Form controls use `--control-line` #8E9085 (3.2:1). #E7E7DE stays for dividers |

### Chart colour

Data marks use `--chart` #5A8A48, a greener step of the sage hue. The brand sage (#71816B)
failed the dataviz skill's chroma floor (OKLCH C 0.038 < 0.10, "reads grey"); #5A8A48 passes
every check of `validate_palette.js` against the white surface. It is used for bars only.

## Typography

| Face | Role |
|---|---|
| Newsreader (variable) | Page titles, problem titles and prompts, section titles, stat values, numbered markers |
| Geist (variable) | All interface text: body, labels, buttons, navigation, tables |
| JetBrains Mono (variable) | Regex patterns, code spans, participant codes, code inputs |

The fonts are bundled from `@fontsource-variable/*` and served by the study site, so
participants' browsers contact no font CDN.

Scale (rem at 16px): 0.78 caption · 0.875 small/labels · 1 body · 1.125 lead · 1.375 section
title · 1.875 page title · 2.625 entry headline. Body line height 1.55; tutor replies 1.65.
Line length stays under ~65 characters for reading text.

## Space, shape, size

- Spacing scale (4px base): 4, 8, 12, 16, 20, 24, 32, 40, 48, 64.
- Radii: 6px chips, code, checkboxes · 10px buttons and inputs · 14px panels.
- Controls: 42px tall (34px small). On phones, tap targets are at least 44px.
- Content widths: 680px reading column (`.measure`), 1180px container, 760px transcript.

## Components (`src/ui.jsx`)

| Component | Notes |
|---|---|
| `Button` | variants `primary`, default (secondary), `ghost`, `danger`; `size="sm"`; `icon` (Lucide); `busy` + `busyText` shows a spinner and keeps the width |
| `Field` | label, optional `tag` (e.g. "Optional"), `hint`, `error`; wires `id`, `aria-describedby` and `aria-invalid` into its control through a render function |
| `Option` | radio or checkbox drawn as a selectable row (native input, restyled) |
| `Check` | plain labelled checkbox |
| `Notice` / `ErrorBox` | info, success, warning, error, neutral; icon plus text, never colour alone |
| `Confirm` | inline two-step confirmation replacing browser dialogs (skip, end session, activate, deactivate) |
| `Tag` | small status label; tones success, warning, error, accent |
| `PageHead` | optional overline, Newsreader title, lead, actions |
| `Ticks` | one mark per hidden test string, filled when it passes (decorative; the text says the same) |
| `CodeDisplay` | participant code with a copy button |
| `Empty`, `Loading`, `Spinner` | empty and loading states |
| `RichText` | tutor text with backtick spans as code, no HTML |
| `Wordmark` | "Klass" in Newsreader with a sage dot |

Researcher-only: `BarList` (`src/admin/BarList.jsx`), a one-series horizontal bar chart in
HTML following the dataviz skill: bars ≤16px, 4px rounded data-end, value at the tip,
per-bar hover and keyboard-focus tooltip, readable without colour.

## Screen patterns

- **Learner pages**: sticky top bar (wordmark, participant code, Withdraw), one reading
  column, white panels. Joining shows a three-step stepper. Tests and the questionnaire have
  a sticky progress bar under the top bar.
- **Tutor workspace**: two columns at ≥1024px. Left, the problem as a page (progress marks,
  title, prompt, how answers are checked) with the session footer (timer, webcam status,
  End session). Right, the transcript and the reply dock. Below 1024px the problem folds
  under its summary line, the session footer becomes one row and the dock sticks to the
  bottom of the screen.
- **Transcript**: tutor turns as plain text beside a sage marker; learner messages in a
  white card; hints, skips and check-ins as one-line italic notes; a ruled line with the new
  problem's title between problems.
- **Researcher area**: sidebar on wide screens (a scrolling tab row on phones), dense tables
  with a pale header row, stat strip, panels with head/body/foot regions.

## Accessibility checklist

- Semantic landmarks (`header`, `nav`, `main`, `aside`, `section` with labels), a skip link,
  one `h1` per screen.
- Visible focus ring everywhere (2px sage outside a 2px white gap).
- Every input has a visible label; hints and errors are linked with `aria-describedby`.
- Errors are announced (`role="alert"`); progress bars expose `aria-valuenow`.
- The transcript is an `aria-live` list; the timer has `role="timer"`.
- Native radios and checkboxes are kept (restyled), so keyboard and screen readers behave as usual.
- Reduced motion turns off transitions and the writing animation.
