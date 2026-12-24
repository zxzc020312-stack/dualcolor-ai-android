#!/usr/bin/env sh
# Local launcher for environments with Gradle installed.
# The cloud build notebook and GitHub Actions install Gradle 8.9 explicitly.
set -eu
if ! command -v gradle >/dev/null 2>&1; then
  echo "Gradle 8.9 is not installed. Install Gradle 8.9 or use the included GitHub workflow." >&2
  exit 1
fi
exec gradle "$@"
