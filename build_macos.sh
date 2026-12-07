#!/usr/bin/env bash
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if ! command -v python3 >/dev/null 2>&1; then
    printf '%s\n' 'Desktop build requires Python 3.10 or later.' >&2
    exit 1
fi
exec python3 "$root/platform/desktop/build.py" macOS "$@"
