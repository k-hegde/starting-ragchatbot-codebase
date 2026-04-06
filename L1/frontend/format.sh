#!/usr/bin/env bash
# Auto-format all frontend files with Prettier
# Run from the frontend/ directory

set -e

cd "$(dirname "$0")"

echo "=== Installing dependencies (if needed) ==="
if [ ! -d node_modules ]; then
  npm install
fi

echo ""
echo "=== Prettier: formatting files ==="
npx prettier --write "**/*.{js,css,html}"

echo ""
echo "Formatting complete."
