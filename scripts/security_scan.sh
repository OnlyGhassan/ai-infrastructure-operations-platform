#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

TRIVY="$ROOT/.local/bin/trivy"
OUT="$ROOT/.local/security-scan"

mkdir -p "$OUT/config-input"

test -x "$TRIVY"

cp -r kubernetes monitoring security "$OUT/config-input/"
cp Dockerfile compose.yaml "$OUT/config-input/"

echo "=== SCANNER VERSION ==="
"$TRIVY" --version

ARCHIVE="$(mktemp "$OUT/image.XXXXXX.tar")"
trap 'rm -f "$ARCHIVE"' EXIT

scan_image() {
    local image="$1"
    local name="$2"

    echo "=== SCANNING $image ==="

    docker image save \
        --platform linux/amd64 \
        -o "$ARCHIVE" "$image"

    "$TRIVY" image \
        --input "$ARCHIVE" \
        --scanners vuln \
        --timeout 10m \
        --exit-code 0 \
        --format json \
        --output "$OUT/$name.json"
}

scan_image aiops-inference:v1 inference
scan_image postgres:16.16-bookworm postgres

echo "=== CONFIGURATION SCAN ==="

"$TRIVY" config \
    --timeout 5m \
    --exit-code 0 \
    --format json \
    --output "$OUT/config.json" \
    "$OUT/config-input"

"$TRIVY" version --format json > "$OUT/version.json"

echo "=== SCANNING COMPLETE ==="
