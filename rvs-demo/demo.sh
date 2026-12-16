#!/bin/bash
set -e
cd "$(dirname "$0")"
clear

echo "1. Приложение, брокер и база"
# ps - что запущено, из всей таблицы оставили сервис, образ и состояние
sudo docker compose ps --format 'table {{.Service}}\t{{.Image}}\t{{.Status}}'
echo

echo "2. Очередь и проверка числа в broker.py"
# -n чтобы было видно на какой строке в коде
grep -nE 'put_nowait|n in seen|n \+ 1 in seen|INSERT INTO' broker.py
echo

echo "3. Проверка POST /increment"
bash test.sh # bash выполняет команды из файла test.sh
echo

echo "4. Журнал приложения"
# logs - что вывело приложение в терминал. tail 3 - последние 3 строки
sudo docker compose logs --tail 3 --no-log-prefix api
