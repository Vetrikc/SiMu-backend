#!/usr/bin/env bash
# Local Kubernetes (kind): cluster + application + dependencies in one namespace.
# Usage: bash scripts/k8s/up.sh [--skip-build]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/../.." && pwd)"
CLUSTER=simu
OVERLAY="$REPO/deploy/k8s/overlays/kind"
MODULES=(api-gateway auth-service user-service music-service playlist-service)

SKIP_BUILD=0
[ "${1:-}" = "--skip-build" ] && SKIP_BUILD=1

for cmd in kind kubectl docker; do
  command -v "$cmd" >/dev/null || { echo "missing $cmd" >&2; exit 1; }
done

if ! kind get clusters 2>/dev/null | grep -qx "$CLUSTER"; then
  echo "==> creating kind cluster"
  kind create cluster --config "$OVERLAY/kind-config.yaml"
fi

echo "==> installing ingress-nginx"
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/main/deploy/static/provider/kind/deploy.yaml
kubectl -n ingress-nginx wait --for=condition=Available deployment/ingress-nginx-controller --timeout=240s

# The host port 8081 is published by the control-plane node, so the controller must run there.
echo "==> pinning ingress-nginx to the control-plane node"
kubectl -n ingress-nginx patch deployment ingress-nginx-controller --type=merge -p '{
  "spec": {"template": {"spec": {
    "nodeSelector": {"kubernetes.io/os": "linux", "ingress-ready": "true"},
    "tolerations": [{"key": "node-role.kubernetes.io/control-plane", "operator": "Exists", "effect": "NoSchedule"}]
  }}}
}'
kubectl -n ingress-nginx rollout status deployment/ingress-nginx-controller --timeout=180s

if [ "$SKIP_BUILD" = "0" ]; then
  echo "==> building application images"
  docker compose -f "$REPO/docker-compose.yml" build "${MODULES[@]}"
fi

echo "==> loading images into kind"
for m in "${MODULES[@]}"; do
  docker tag "simu-$m:latest" "simu-$m:kind"
  kind load docker-image "simu-$m:kind" --name "$CLUSTER"
done
if docker image inspect bitnamilegacy/minio:latest >/dev/null 2>&1; then
  docker tag bitnamilegacy/minio:latest bitnamilegacy/minio:kind
  kind load docker-image bitnamilegacy/minio:kind --name "$CLUSTER"
fi

echo "==> namespace and secrets"
kubectl create namespace simu --dry-run=client -o yaml | kubectl apply -f -
bash "$SCRIPT_DIR/secret.sh"
kubectl apply -f "$REPO/deploy/k8s/base/secret.yaml"

echo "==> applying manifests"
kubectl -n simu delete job minio-init --ignore-not-found >/dev/null 2>&1 || true
kubectl apply -k "$OVERLAY"

echo "==> waiting for dependencies"
for d in auth-db user-db music-db playlist-db redis kafka minio mailhog; do
  kubectl -n simu rollout status "deploy/$d" --timeout=300s
done
kubectl -n simu wait --for=condition=complete job/minio-init --timeout=180s || echo "minio-init not completed, continuing"

echo "==> waiting for services"
for d in api-gateway auth-service user-service music-service playlist-service; do
  kubectl -n simu rollout status "deploy/$d" --timeout=360s
done

cat <<EOF

Cluster ready.
  Pods:    kubectl -n simu get pods
  Health:  curl -H 'Host: simu.local' http://localhost:8081/actuator/health
  Signup:  curl -H 'Host: simu.local' -H 'Content-Type: application/json' \\
             -d '{"username":"kinduser","email":"kind@example.com","password":"Password123"}' \\
             http://localhost:8081/api/v1/auth/signup

To drop the Host header, add "127.0.0.1 simu.local" to your hosts file.
EOF
