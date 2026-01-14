#!/usr/bin/env bash
# Check for CRLF line endings in files that must be LF for Linux/Docker execution
# Exit 1 if any CRLF found; exit 0 if clean

set -euo pipefail

# File patterns to check (space-separated globs for git ls-files)
PATTERNS=(
  "*.sh"
  "Dockerfile*"
  "*.dockerfile"
  "docker-compose*.yml"
  "docker-compose*.yaml"
  "*.env"
  ".env.*"
  "Makefile"
  "*.mk"
  "*.py"
)

echo "Checking for CRLF line endings in critical files..."

found_crlf=0

for pattern in "${PATTERNS[@]}"; do
  # Get matching files from git
  files=$(git ls-files "$pattern" 2>/dev/null || true)
  
  if [[ -z "$files" ]]; then
    continue
  fi
  
  # Check each file for carriage returns
  while IFS= read -r file; do
    if [[ ! -f "$file" ]]; then
      continue
    fi
    
    # grep returns 0 if found, 1 if not found
    if grep -qU $'\r' "$file" 2>/dev/null; then
      echo "❌ CRLF found: $file"
      found_crlf=1
    fi
  done <<< "$files"
done

if [[ $found_crlf -eq 1 ]]; then
  echo ""
  echo "FAIL: CRLF line endings detected in one or more files."
  echo "Fix with: make fix-eol"
  exit 1
else
  echo "✅ All checked files have LF line endings."
  exit 0
fi
