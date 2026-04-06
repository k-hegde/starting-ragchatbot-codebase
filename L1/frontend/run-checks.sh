#!/usr/bin/env bash
# Frontend code quality checks
# Run from the frontend/ directory

set -e

cd "$(dirname "$0")"

echo "=== Installing dependencies (if needed) ==="
if [ ! -d node_modules ]; then
  npm install
fi

echo ""
echo "=== Prettier: format check ==="
npx prettier --check "**/*.{js,css,html}"

echo ""
echo "=== ESLint: lint check ==="
npx eslint script.js

echo ""
echo "All checks passed."
