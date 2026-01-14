#!/usr/bin/env bash
# Fix CRLF line endings in tracked files that should be LF
# Safe to run repeatedly

set -euo pipefail

echo "Fixing CRLF → LF in tracked files..."

# File patterns to fix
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
  "*.toml"
  "*.ini"
  "*.yml"
  "*.yaml"
  "*.json"
  "*.md"
  "*.txt"
)

fixed_count=0

for pattern in "${PATTERNS[@]}"; do
  files=$(git ls-files "$pattern" 2>/dev/null || true)
  
  if [[ -z "$files" ]]; then
    continue
  fi
  
  while IFS= read -r file; do
    if [[ ! -f "$file" ]]; then
      continue
    fi
    
    # Check if file has CRLF
    if grep -qU $'\r' "$file" 2>/dev/null; then
      echo "Fixing: $file"
      sed -i 's/\r$//' "$file"
      fixed_count=$((fixed_count + 1))
    fi
  done <<< "$files"
done

if [[ $fixed_count -gt 0 ]]; then
  echo "✅ Fixed $fixed_count file(s)."
  echo "Run: git add --renormalize . && git commit -m 'Normalize line endings to LF'"
else
  echo "✅ No CRLF found - all files already have LF endings."
fi
