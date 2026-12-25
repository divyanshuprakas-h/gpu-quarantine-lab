#!/usr/bin/env bash
# Linux runner. Never uses the caller's kubeconfig.
set -euo pipefail
cd "$(dirname "$0")"
phase=${1:-placement}
case "$phase" in placement|eviction|quota) ;; *) echo "Use placement, eviction or quota" >&2; exit 2 ;; esac
tmp=$(mktemp -d)
export KUBECONFIG="$tmp/config"
name="quarantine-$(python3 -c 'import secrets; print(secrets.token_hex(6))')"
cleanup() {
  if [[ "$?" != 0 && -s "$KUBECONFIG" ]]; then
    kubectl get pods -A -o wide || true
    kubectl get events -A --sort-by=.metadata.creationTimestamp | tail -35 || true
  fi
  kind delete cluster --name "$name" || true
  rm -rf "$tmp"
}
trap cleanup EXIT
kind create cluster --name "$name" --wait 180s --image kindest/node:v1.37.0@sha256:a1ed56cfb0e7b93589bdf97c8cd566405a265939e3620fc4f5de89adff580ae5 --config=- <<'YAML'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
featureGates:
  GenericWorkload: true
runtimeConfig:
  scheduling.k8s.io/v1beta1: "true"
YAML
kubectl version
kubectl get devicetaintrules.resource.k8s.io
kwok=https://github.com/kubernetes-sigs/kwok/releases/download/v0.8.0
kubectl apply -f "$kwok/kwok.yaml"
kubectl apply -f "$kwok/stage-fast.yaml"
kubectl rollout status deployment/kwok-controller -n kube-system --timeout=180s
kubectl delete stages.kwok.x-k8s.io pod-complete
if [[ "$phase" != quota ]]; then
  python3 -u live.py "$phase"
  exit 0
fi
kubectl apply --server-side -f https://github.com/kubernetes-sigs/kueue/releases/download/v0.20.0/manifests.yaml
kubectl -n kueue-system rollout status deployment/kueue-controller-manager --timeout=240s
python3 - <<'PY'
import json, subprocess, yaml
cmd = ["kubectl","-n","kueue-system"]
maps = json.loads(subprocess.check_output(cmd+["get","configmap","-o","json"]))["items"]
key="controller_manager_config.yaml"
cm, = [m for m in maps if key in m.get("data",{})]
config=yaml.safe_load(cm["data"][key])
config.setdefault("resources",{})["deviceClassMappings"]=[{"name":"example.com/gpu","deviceClassNames":["lab-gpu"]}]
subprocess.run(cmd+["patch","configmap",cm["metadata"]["name"],"--type=merge","-p",json.dumps({"data":{key:yaml.safe_dump(config)}})],check=True)
PY
kubectl -n kueue-system rollout restart deployment/kueue-controller-manager
kubectl -n kueue-system rollout status deployment/kueue-controller-manager --timeout=240s
python3 -u live.py quota
