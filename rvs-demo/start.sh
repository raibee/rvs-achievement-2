#!/bin/bash
set -e # если команда упала, дальше не идем
cd "$(dirname "$0")" # переходим туда, где лежит сам скрипт

# если бд уже есть, пароль оставляем старый
if [ ! -f .env ]; then
    # генерируем пароль. umask 077 чтобы файл мог читать только владелец
    (umask 077; echo "DB_PASSWORD=$(openssl rand -hex 16)" > .env)
fi

chmod 644 schema.sql # postgres в контейнере тоже должен прочитать файл
# compose читает compose.yaml, --build собирает образ, up запускает, -d в фоне
sudo docker compose up -d --build
# контейнер уже запустился, а сервер внутри может еще грузиться
curl -fs --retry 30 --retry-all-errors --retry-delay 1 http://127.0.0.1:8080/docs -o /dev/null
echo "Готово. Для проверки запусти bash test.sh"
