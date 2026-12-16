#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
source k8s/local.sh
ns=rvs-demo

# namespace - отдельная область в кластере для нашей работы
kubectl apply -f - <<EOF
apiVersion: v1
kind: Namespace
metadata:
  name: $ns
EOF

# в .env лежит пароль от бд. в гит его не кладем
if [ ! -f .env ]; then
    (umask 077; echo "DB_PASSWORD=$(openssl rand -hex 16)" > .env)
fi
grep -q '^DB_PASSWORD=.' .env || { echo "В .env нет DB_PASSWORD"; exit 1; }
# в data у Secret значение в base64. это кодировка, пароль все равно никому не показываем
# ConfigMap нужен чтобы передать наш schema.sql в контейнер с postgres
kubectl -n "$ns" apply --server-side -f - <<EOF
apiVersion: v1
kind: Secret
metadata:
  name: rvs-password
data:
  DB_PASSWORD: $(sed -n 's/^DB_PASSWORD=//p' .env | head -n 1 | tr -d '\r\n' | base64 -w 0)
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: rvs-schema
data:
  schema.sql: |
$(sed 's/^/    /' schema.sql)
EOF

# старый api писал напрямую в бд. ждем пока он закончит, потом брокер прочитает таблицу
old=$(kubectl -n "$ns" get deploy rvs-api --ignore-not-found -o jsonpath='{.spec.template.spec.containers[0].image}')
if [[ -n "$old" && "$old" != *:ordered-v1 ]]; then
    kubectl -n "$ns" scale deployment/rvs-api --replicas=0
    kubectl -n "$ns" wait --for=delete pods -l app=rvs-api --timeout=750s
fi

kubectl -n "$ns" apply -f - < k8s/rvs.yaml
kubectl -n "$ns" rollout status deployment/rvs-db --timeout=750s
kubectl -n "$ns" rollout status statefulset/rvs-broker --timeout=750s
kubectl -n "$ns" rollout status deployment/rvs-api --timeout=750s
kubectl -n "$ns" get pods,svc,ingress
