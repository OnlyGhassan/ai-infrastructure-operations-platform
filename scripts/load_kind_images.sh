#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CLUSTER="aiops-local"
NODE="aiops-local-control-plane"
PLATFORM="linux/amd64"

export KUBECONFIG="$ROOT/.local/kubeconfig"

if [[ "$(kubectl config current-context)" != "kind-aiops-local" ]]; then
    echo "Unexpected Kubernetes context."
    exit 1
fi

if [[ $# -eq 0 ]]; then
    echo "Usage: bash scripts/load_kind_images.sh IMAGE [IMAGE...]"
    exit 1
fi

mkdir -p "$ROOT/.local"

ARCHIVE_DIR="$(mktemp -d "$ROOT/.local/image-import.XXXXXX")"

trap 'rm -rf "$ARCHIVE_DIR"' EXIT

for image in "$@"; do
    echo "=== Loading $image ==="

    docker image save \
        --platform "$PLATFORM" \
        --output "$ARCHIVE_DIR/image.tar" \
        "$image"

    kind load image-archive \
        "$ARCHIVE_DIR/image.tar" \
        --name "$CLUSTER"

    rm -f "$ARCHIVE_DIR/image.tar"

    docker exec "$NODE" crictl inspecti "$image" > /dev/null

    echo "PASS: $image"
done

echo
echo "All requested images imported successfully."
