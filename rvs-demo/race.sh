#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
source k8s/local.sh

mode=${1:-k8s}
case "$mode" in
    k8s)    port=30083; extra=(http://127.0.0.1:18080/increment) ;;
    docker) port=8080; extra=() ;;
    *) echo "bash race.sh [docker|k8s]"; exit 1 ;;
esac

sql() {
    if [ "$mode" = docker ]; then
        sudo docker compose exec -T db psql -U postgres -d achievement2 -Atc "$1"
    else
        kubectl -n rvs-demo exec deploy/rvs-db -- psql -U postgres -d achievement2 -Atc "$1"
    fi
}

# ищу свободное место для 7 чисел. восьмое тоже проверяю, оно влияет на последнее
n=$(sql "SELECT x FROM generate_series(0,94) AS s(x)
         WHERE NOT EXISTS (SELECT 1 FROM processed_numbers WHERE n BETWEEN x AND x+7)
         ORDER BY x < 5, x LIMIT 1")
if [[ ! "$n" =~ ^[0-9]+$ ]]; then
    echo "Нет свободного диапазона. Все старые записи оставил на месте."
    exit 1
fi

echo "$mode   POST /increment   $port${extra[*]:+ и 18080}"
expected=$(python3 race.py "http://127.0.0.1:$port/increment" "$n" "${extra[@]}")
actual=$(sql "SELECT string_agg(n::text, ',' ORDER BY n) FROM processed_numbers
              WHERE n BETWEEN $n AND $((n+7))")
echo "В PostgreSQL записаны числа $actual"
if [[ "$actual" != "$expected" ]]; then
    echo "Ошибка. Ожидались числа $expected"
    exit 1
fi
echo "ОК — дублей нет, ответы и записи в базе совпали"
