#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

mkdir -p "$ROOT/.local/gpu/cache"

IMAGE="pytorch/pytorch:2.8.0-cuda12.6-cudnn9-runtime@sha256:dab81780fd94483b67b4b5679cc0024939b08e48540d39476d284cb29002ed69"

docker run --rm --gpus all \
    --user "$(id -u):$(id -g)" \
    -e HOME=/tmp \
    -e TORCH_HOME=/cache \
    -v "$ROOT/gpu:/workspace:ro" \
    -v "$ROOT/.local/gpu:/evidence" \
    -v "$ROOT/.local/gpu/cache:/cache" \
    "$IMAGE" \
    python /workspace/benchmark.py \
    2>&1 | tee "$ROOT/.local/gpu/inference-benchmark.txt"
