#!/bin/sh
set -eu
here=$(CDPATH='' cd "$(dirname "$0")" && pwd)
cd "${KUBE_SRC:-$here/../kubernetes-lab}"
test -f staging/src/k8s.io/dynamic-resource-allocation/structured/allocator.go || { echo "Set KUBE_SRC to the Kubernetes source tree" >&2; exit 1; }
if [ "${1:-}" = test ]; then
  exec go test -count=1 -v "$here/lab.go" "$here/lab_test.go" "$here/validation_test.go"
fi
exec go run "$here/lab.go" "$@"
