#!/bin/bash
set -e
cd "$(dirname "$0")"

sql() { # exec запускает команду в работающем контейнере db
    # psql - терминал для postgres. $1 это запрос, который передали в sql
    # -Atc чтобы выполнить запрос и забрать сам ответ без шапки таблицы
    sudo docker compose exec -T db psql -U postgres -d achievement2 -Atc "$1"
}

# если каждый раз слать 5, со второго запуска оба запроса дадут ошибку
# MAX(n) - самое большое число в таблице. прибавляем 1
# если в таблице пусто, MAX вернет NULL, тогда COALESCE возьмет 5
n=$(sql "SELECT COALESCE(MAX(n) + 1, 5) FROM processed_numbers")
if [ "$n" -gt 100 ]; then
    echo "Дошли до верхней границы 100"
    exit 1
fi

send() {
    # curl шлет запрос. -H указываем, что передаем JSON, -d сами данные
    # -w дописывает код ответа, например 200 если все ок
    answer=$(curl -sS --max-time 10 -w '  HTTP %{http_code}' -H 'Content-Type: application/json' \
        -d "{\"number\": $n}" http://127.0.0.1:8080/increment)
    echo "$answer"
}

echo "Два запроса с числом $n"
send & # & - не ждем ответ и сразу шлем второе такое же число
first=$! # номер процесса, который запустили в фоне
send
wait "$first" # ждем, чтобы не полезть в бд раньше времени

echo "Сколько раз записали $n в базу" # count(*) считает строки с этим числом
sql "SELECT count(*) FROM processed_numbers WHERE n = $n"
