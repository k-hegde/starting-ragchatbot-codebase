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
