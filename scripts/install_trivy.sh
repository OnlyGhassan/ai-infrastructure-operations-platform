#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

VERSION=0.77.0
ARCHIVE="trivy_${VERSION}_Linux-64bit.tar.gz"

BASE="https://github.com/aquasecurity/trivy/releases/download/v${VERSION}"

mkdir -p "$ROOT/.local/bin"
mkdir -p "$ROOT/.local/trivy-install"

cd "$ROOT/.local/trivy-install"

curl -fL --retry 3 \
    "$BASE/$ARCHIVE" \
    -o "$ARCHIVE"

curl -fL --retry 3 \
    "$BASE/trivy_${VERSION}_checksums.txt" \
    -o checksums.txt

grep -F "$ARCHIVE" checksums.txt |
    sha256sum --check

tar -xzf "$ARCHIVE" trivy

install -m 755 trivy "$ROOT/.local/bin/trivy"

"$ROOT/.local/bin/trivy" --version
