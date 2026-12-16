#!/bin/bash
set -e # если команда упала, дальше не идем
cd "$(dirname "$0")" # переходим туда, где лежит сам скрипт

# если бд уже есть, пароль оставляем старый
if [ ! -f .env ]; then
    # генерируем пароль. umask 077 чтобы файл мог читать только владелец
    (umask 077; echo "DB_PASSWORD=$(openssl rand -hex 16)" > .env)
fi

chmod 644 schema.sql # postgres в контейнере тоже должен прочитать файл
# сначала собираем один образ для api и брокера
sudo docker compose build api
# старый api писал в бд напрямую, останавливаем его до запуска брокера
sudo docker compose stop api
sudo docker compose up -d --no-build db broker api
# контейнер уже запустился, а сервер внутри может еще грузиться
curl -fs --retry 30 --retry-all-errors --retry-delay 1 http://127.0.0.1:8080/health -o /dev/null
echo "Готово. Для проверки запусти bash test.sh"
