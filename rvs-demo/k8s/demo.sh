#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
source k8s/local.sh
clear

echo "kubectl -n rvs-demo get pods"
kubectl -n rvs-demo get pods
echo
kubectl -n rvs-demo get deploy,sts,svc,ingress
echo

# psql запускаем в поде с базой. тут своя таблица, отдельно от docker compose
sql() {
    kubectl -n rvs-demo exec deployment/rvs-db -- psql -U postgres -d achievement2 -Atc "$1"
}

n=$(sql "SELECT COALESCE(MAX(n)+1,5) FROM processed_numbers")
if [ "$n" -gt 100 ]; then
    echo "Вышли за предел 100"
    exit 1
fi

url=http://127.0.0.1:30083/increment
send() {
    answer=$(curl --max-time 20 -sS -w '  HTTP %{http_code}' -H 'Content-Type: application/json' \
        -d "{\"number\":$n}" "$url")
    echo "$answer"
}

echo "POST $url   number=$n"
send &
first=$!
send
wait "$first"
echo "Сколько раз записали $n в PostgreSQL"
sql "SELECT count(*) FROM processed_numbers WHERE n=$n"
