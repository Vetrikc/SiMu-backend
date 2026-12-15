#!/usr/bin/env bash
# Installs kube-prometheus-stack (Prometheus Operator + Prometheus + Grafana) into kind.
# Usage: bash deploy/monitoring/kube-prometheus-stack.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/../.." && pwd)"
VALUES="$SCRIPT_DIR/kube-prometheus-values.yaml"
DASHBOARD="$REPO/deploy/monitoring/grafana/provisioning/dashboards/simu-overview.json"

command -v helm >/dev/null || { echo "helm is required" >&2; exit 1; }
command -v kubectl >/dev/null || { echo "kubectl is required" >&2; exit 1; }

echo "==> dashboard configmap"
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -
kubectl -n monitoring create configmap simu-grafana-dashboard \
  --from-file=simu-overview.json="$DASHBOARD" \
  --dry-run=client -o yaml | kubectl apply -f -

echo "==> repository"
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts >/dev/null 2>&1 || true
helm repo update >/dev/null

echo "==> install"
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  -f "$VALUES" \
  --wait --timeout 10m

echo
echo "Grafana:    kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80"
echo "            http://localhost:3000  (admin / admin)"
echo "Prometheus: kubectl -n monitoring port-forward svc/monitoring-kube-prometheus-prometheus 9090:9090"
echo "Dashboard:  Dashboards -> SiMu -> SiMu overview"
