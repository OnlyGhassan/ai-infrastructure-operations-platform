#!/usr/bin/env bash

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

cd "$PROJECT_ROOT"
source "$PROJECT_ROOT/.venv/bin/activate"

export KUBECONFIG="$PROJECT_ROOT/.local/kubeconfig"

echo "AI Infrastructure & Operations Platform"
echo "Python: $(python --version)"
echo "Kubernetes context: $(kubectl config current-context)"
