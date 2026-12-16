#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
source k8s/local.sh

sql() {
    if [ "$mode" = docker ]; then
        sudo docker compose exec -T db psql -U postgres -d achievement2 -Atc "$1"
    else
        kubectl -n rvs-demo exec deploy/rvs-db -- psql -U postgres -d achievement2 -Atc "$1"
    fi
}

mode=${1:-k8s}
case "$mode" in
    k8s) port=30083 ;;
    docker) port=8080 ;;
    *) echo "bash race.sh [docker|k8s]"; exit 1 ;;
esac
n=$(sql "SELECT COALESCE(MAX(n)+1,5) FROM processed_numbers")
if ((n > 95)); then echo "Нужны свободные числа до 100"; exit 1; fi
echo "$mode   POST /increment   port=$port"
result=$(python3 race.py "http://127.0.0.1:$port/increment" "$n")
echo "$result"
expected=$(echo "$result" | tail -1 | cut -d" " -f4)
actual=$(sql "SELECT count(*) FROM processed_numbers WHERE n BETWEEN $n AND $((n+5))")
copies=$(sql "SELECT count(*) FROM processed_numbers WHERE n=$n")
echo "В PostgreSQL новых строк $actual. Число $n записано $copies раз."
[[ "$actual" == "$expected" && "$copies" == 1 ]]
echo "OK — дублей нет, ответы совпали с базой"
