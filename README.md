# Ачивка № 2. Линейная клиент-серверная архитектура

Клиент отправляет `POST /increment` с целым числом от 0 до 100. При первом успешном запросе система сохраняет число `n` в PostgreSQL и возвращает `n + 1`.

Путь запроса: клиент → Caddy (порт 8080) → FastAPI (порт 8000) → PostgreSQL.

## Ход работы

1. Нарисовал [две UML-диаграммы](achivka-2-components.drawio). На первой показал компоненты системы, на второй — порядок запросов и ответов при успехе и ошибке.
2. Первую версию написал с `set`: обработанные числа хранились в памяти и пропадали после перезапуска. Затем перенёс их в таблицу `processed_numbers`. Перед записью приложение проверяет, встречалось ли `n` или `n + 1`.
3. Подключил Caddy и проверил всю цепочку. Отправил `100` и получил `101`. Затем отправил `100` повторно и отдельно `99`. В обоих случаях получил ошибку `409` со своей причиной. Причина также выводится в терминал FastAPI.

## Запуск на Windows

Понадобятся Python 3.13, запущенный PostgreSQL 17 и Caddy 2. Команды выполняются в PowerShell из папки проекта.

### 1. Установить библиотеки Python

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\requirements.txt
```

### 2. Подготовить базу

Введите пароль, заданный для пользователя `postgres` при установке PostgreSQL. Приложение возьмёт его из переменной текущего терминала.

```powershell
$env:PGPASSWORD = (Get-Credential -UserName postgres -Message 'Пароль PostgreSQL').GetNetworkCredential().Password
```

При первом запуске создайте базу и таблицу:

```powershell
$pgBin = "$env:ProgramFiles\PostgreSQL\17\bin"
& "$pgBin\createdb.exe" -h 127.0.0.1 -U postgres achievement2
& "$pgBin\psql.exe" -h 127.0.0.1 -U postgres -d achievement2 -v ON_ERROR_STOP=1 -f .\schema.sql
```

### 3. Запустить FastAPI и Caddy

В том же терминале, где ввели пароль, запустите FastAPI:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Откройте второй терминал в папке проекта и запустите Caddy:

```powershell
caddy run --config .\Caddyfile
```

### 4. Проверить через браузер

Откройте [страницу API](http://127.0.0.1:8080/docs), раскройте `POST /increment` и нажмите `Try it out`. На пустой базе отправьте запросы по порядку кнопкой `Execute`.

| Тело запроса | HTTP-код | Ожидаемый результат |
|---|---|---|
| `{"number": 100}` | 200 | `{"result": 101}` |
| `{"number": 100}` | 409 | Это число уже поступало |
| `{"number": 99}` | 409 | Уже обработано число на 1 больше |

В таблице останется одно число — `100`.