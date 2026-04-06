# Frontend Changes

## Code Quality Tooling Added

### Tools Introduced

| Tool | Purpose | Config file |
|---|---|---|
| [Prettier](https://prettier.io/) | Automatic code formatter for JS, CSS, HTML | `.prettierrc` |
| [ESLint](https://eslint.org/) | JavaScript linter | `.eslintrc.json` |

> Note: **Black** is a Python-only formatter. The frontend equivalent used here is **Prettier**, which serves the same role (opinionated, zero-config-by-default auto-formatter) for JS/CSS/HTML.

---

### New Files

**`frontend/package.json`**
- Declares `prettier` and `eslint` as dev dependencies.
- npm scripts:
  - `npm run format` — auto-format all JS/CSS/HTML files in place
  - `npm run format:check` — check formatting without writing (CI-safe)
  - `npm run lint` — run ESLint on `script.js`
  - `npm run check` — run both format check and lint together

**`frontend/.prettierrc`**
- Single quotes, semicolons, 2-space indent, trailing commas (ES5), 100-char print width, LF line endings.

**`frontend/.eslintrc.json`**
- Targets browser + ES2021 environment.
- Extends `eslint:recommended`.
- Declares `marked` (CDN global) as a known readonly global.
- Key rules: `no-var` (error), `prefer-const` (error), `eqeqeq` (error), `no-unused-vars` (warn).

**`frontend/format.sh`**
- Convenience script: installs deps if missing, then runs `prettier --write` to auto-format all files.

**`frontend/run-checks.sh`**
- CI-style check script: installs deps if missing, runs Prettier check-only mode, then ESLint. Exits non-zero on any failure.

---

### Formatting Applied to Existing Code

**`frontend/script.js`**
- Removed duplicate blank line before `// Chat Functions` section.
- Removed trailing whitespace after `newChatButton` event listener registration.

No changes were made to `index.html` or `style.css` — both were already consistently formatted.

---

### Usage

```bash
cd L1/frontend

# One-time setup
npm install

# Auto-format everything (equivalent of running Black)
npm run format
# or: ./format.sh

# Check formatting without modifying (for CI)
npm run format:check

# Lint JavaScript
npm run lint

# Run all checks
npm run check
# or: ./run-checks.sh
```

---

## Feature: Dark/Light Mode Toggle Button

### Files Modified

- `frontend/index.html`
- `frontend/style.css`
- `frontend/script.js`

---

### What Was Added

#### `index.html`
- Added a `<button id="themeToggle" class="theme-toggle">` element as the first child of `.container`, before the sidebar/chat layout.
- Button contains two inline SVGs: a **sun icon** (shown in dark mode) and a **moon icon** (shown in light mode), both from Feather Icons.
- `aria-label` and `title` attributes make the button accessible and self-describing.
- Bumped `style.css` and `script.js` cache-busting version parameters.

#### `style.css`
- **`:root.light-mode`** — new CSS variable block overriding background, surface, text, and border colors for light theme. Primary/accent colors (`--primary-color`, `--primary-hover`, `--focus-ring`, `--user-message`) are shared between themes.
- **`.theme-transitioning *`** — temporary class applied during toggle that enables `transition` on all elements' background, color, border, and box-shadow for a smooth 0.3s cross-fade.
- **`.theme-toggle`** — fixed-position circular button (40×40px, `border-radius: 50%`) anchored at `top: 1rem; right: 1rem; z-index: 1000`. Styled with `var(--surface)` background and `var(--border-color)` border so it adapts to the active theme. Hover lifts (`scale(1.08)`) and focus shows a blue ring matching the rest of the UI.
- **Icon visibility** — `.icon-sun` is shown by default (dark mode); `.icon-moon` is shown when `:root.light-mode` is active. Each icon has `opacity` and `rotate` transitions for a smooth swap animation.
- **Light-mode overrides** — source pills, inline code/pre blocks, error/success messages, button shadows, and welcome-message shadow all receive targeted overrides for correct contrast on light surfaces.

#### `script.js`
- **IIFE at top-level** — immediately reads `localStorage.getItem('theme')` and adds `light-mode` to `<html>` before DOM paint, preventing a flash of the wrong theme on page load.
- **`themeToggle` DOM reference** — added alongside existing element refs.
- **`toggleTheme()`** — adds `theme-transitioning` to `<html>`, toggles `light-mode`, persists choice to `localStorage`, then removes `theme-transitioning` after 350ms.
- **`setupEventListeners()`** — wires `click` on `themeToggle` to `toggleTheme()`.

---

### Design Decisions

| Decision | Reason |
|---|---|
| Fixed positioning (not in sidebar/header) | Header is `display: none`; fixed keeps the button reachable at all viewport sizes and scroll positions. |
| CSS variable override pattern | All existing colors already used `var(--*)`, so a single `:root.light-mode` block is sufficient — no selector-level changes needed. |
| `theme-transitioning` temporary class | Avoids permanent `transition` on every element (which can slow interactions); transitions are only active during the ~350ms toggle window. |
| IIFE for early theme application | Prevents flash of dark theme when user prefers light; runs synchronously before first paint. |
| `aria-label` + `title` on button | Screen readers announce the action; sighted users get a tooltip; keyboard users can tab to and activate the button. |

---

## Feature: Light Theme CSS Variables (full accessibility pass)

### Files Modified

- `frontend/style.css`

---

### What Changed

#### `:root.light-mode` variable block (expanded)

The previous light-mode block shared `--primary-color`, `--primary-hover`, and `--focus-ring` with dark mode. These were audited against WCAG contrast requirements and replaced with dedicated light-mode values:

| Variable | Dark mode | Light mode | Contrast on light bg | WCAG |
|---|---|---|---|---|
| `--primary-color` | `#2563eb` | `#1d4ed8` | 6.5:1 | AA |
| `--primary-hover` | `#1d4ed8` | `#1e40af` | 8.1:1 | AAA |
| `--text-primary` | `#f1f5f9` | `#0f172a` | 18.1:1 | AAA |
| `--text-secondary` | `#94a3b8` | `#475569` | 7.1:1 | AAA |
| `--border-color` | `#334155` | `#cbd5e1` | — (decorative) | — |
| `--focus-ring` | `rgba(37,99,235,.2)` | `rgba(29,78,216,.3)` | — (outline) | — |
| `--shadow` | dark/heavy | lighter, low-opacity | — | — |
| `--welcome-border` | `#93c5fd` (faint) | `#3b82f6` (visible) | — (decorative) | — |

#### Targeted light-mode selector overrides (new)

Elements with **hardcoded dark-mode colours** in the base stylesheet that wouldn't update via CSS variables alone:

| Element | Problem | Fix |
|---|---|---|
| `.source-pill` | Text `#93c5fd` → ~2.2:1 on white (fail) | `color: #1d4ed8` (6.5:1) |
| `.message-content code/pre` | `rgba(0,0,0,0.2)` overlay too dark | Lightened to `0.05–0.06` opacity; added visible border on `pre` |
| `.error-message` | `#f87171` text → ~2.6:1 on white (fail) | `color: #b91c1c` (6.3:1) |
| `.success-message` | `#4ade80` text → ~1.7:1 on white (fail) | `color: #15803d` (5.7:1) |
| `.new-chat-button` shadow | `rgba(37,99,235,...)` | Re-tuned to `rgba(29,78,216,...)` to match updated primary |
| `#sendButton` hover shadow | `rgba(37,99,235,...)` | Re-tuned to `rgba(29,78,216,...)` |
| `.welcome-message` shadow | `0 4px 16px rgba(0,0,0,0.2)` | Softened to `rgba(0,0,0,0.08)` |

---

## Feature: JavaScript Theme Functionality

### Files Modified

- `frontend/script.js`

---

### What Changed

#### IIFE — system colour-scheme awareness

The top-of-file IIFE that applies the theme before paint was extended to fall back to the OS preference when no explicit choice exists in `localStorage`:

```
Priority: localStorage value → prefers-color-scheme → default (dark)
```

Previously a first-time visitor always got dark mode regardless of their OS setting. Now a visitor whose OS is set to light theme gets light mode automatically on first load.

#### `syncToggleButton()` — accessible state management

New function called on DOMContentLoaded and after every `toggleTheme()` call. It keeps two ARIA attributes in sync with the current theme:

| Attribute | Value when light | Value when dark |
|---|---|---|
| `aria-pressed` | `"true"` | `"false"` |
| `aria-label` | `"Switch to dark mode"` | `"Switch to light mode"` |
| `title` | `"Switch to dark mode"` | `"Switch to light mode"` |

`aria-pressed` communicates current state to screen readers. The `aria-label`/`title` text is written as the *next action* (what will happen on click) rather than the current state, which is the conventional pattern for toggle buttons.

#### `toggleTheme()` — unchanged logic, `syncToggleButton()` added

The transition mechanism (add `theme-transitioning`, toggle `light-mode`, persist to `localStorage`, remove `theme-transitioning` after 350 ms) is unchanged. `syncToggleButton()` is now called immediately after the class toggle so ARIA state reflects the new theme before the transition finishes.

---

## Feature: data-theme Attribute Migration

### Files Modified

- `frontend/style.css`
- `frontend/script.js`

---

### What Changed

#### CSS — `:root.light-mode` → `:root[data-theme="light"]` (14 selectors)

All light-theme CSS selectors were migrated from the class-based pattern to an attribute selector:

```css
/* Before */
:root.light-mode { … }
:root.light-mode .source-pill { … }

/* After */
:root[data-theme="light"] { … }
:root[data-theme="light"] .source-pill { … }
```

`:root[data-theme="light"]` was chosen over the bare `[data-theme="light"]` to preserve the original specificity of `(0,1,1)` — identical to `:root.light-mode` — so no cascade order changes were needed anywhere in the file.

#### JS IIFE — always writes `data-theme`

The IIFE now always sets the attribute (to either `"light"` or `"dark"`) so the attribute is present from the very first rendered frame:

```js
document.documentElement.setAttribute('data-theme', theme); // 'light' or 'dark'
```

Previously it only added a class for light mode; dark mode had no explicit marker on the element.

#### JS `toggleTheme()` — reads/writes `data-theme` attribute

```js
// Before
root.classList.toggle('light-mode');
const isLight = root.classList.contains('light-mode');

// After
const newTheme = root.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
root.setAttribute('data-theme', newTheme);
```

#### JS `syncToggleButton()` — reads `data-theme` attribute

```js
// Before
const isLight = document.documentElement.classList.contains('light-mode');

// After
const isLight = document.documentElement.getAttribute('data-theme') === 'light';
```

#### No `.light-mode` class references remain

Verified with a grep across both files — zero matches for `light-mode` or any `classList` call referencing it.
