import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from threading import Barrier
from urllib.parse import urlsplit

repeat = "Это число уже поступало"
higher = "Уже обработано число на 1 больше"


def send(number, index=0, start=None):
    url = urls[index % len(urls)]  # чередую NodePort и Ingress
    conn = HTTPConnection(url.hostname, url.port, timeout=40)
    try:
        if start:
            start.wait(timeout=25)
        conn.request("POST", url.path, json.dumps({"number": number}),
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        data = json.loads(response.read())
        order = response.getheader("X-Order", "")
        if not order.isdigit() or int(order) < 1:
            raise ValueError(f"Число {number}, HTTP {response.status}: нет корректного X-Order")
        if response.status == 200 and type(data.get("result")) is int and data["result"] == number + 1:
            return int(order), number, 200, index + 1
        reason = repeat if number == n else higher
        if response.status == 409 and data.get("detail") == reason:
            return int(order), number, 409, index + 1
        raise ValueError(f"{url.port}, число {number}: HTTP {response.status}, {data}")
    finally:
        conn.close()


def together(numbers):
    # стартуем вместе, но тысячу потоков ради тысячи запросов не создаем
    workers = min(24, len(numbers))
    start = Barrier(workers)
    with ThreadPoolExecutor(workers) as pool:
        jobs = [pool.submit(send, x, i, start if i < workers else None)
                for i, x in enumerate(numbers)]
        return [job.result() for job in jobs]


def report(text):
    print(text, file=sys.stderr)


def check():
    # время прихода ответов может отличаться, смотрю порядок у брокера
    same = sorted(together([n] * count))
    codes = [item[2] for item in same]
    first = same[0]
    report(f"Число {n}, запросов {count}. HTTP 200 — {codes.count(200)}, HTTP 409 — {codes.count(409)}")
    report(f"Первым был запрос №{first[3]}, X-Order={first[0]}, HTTP {first[2]}")
    if codes != [200] + [409] * (count - 1):
        sys.exit("Пройти должен только первый запрос по X-Order")

    # меньший первым — оба проходят. больший первым — меньший получит отказ
    ordered = [send(n + 1), send(n + 2, 1), send(n + 4, 1), send(n + 3)]
    pair = sorted(together([n + 5, n + 6]))
    orders = [item[0] for item in same + ordered + pair]
    if any(a >= b for a, b in zip(orders, orders[1:])):
        sys.exit("X-Order повторился или нарушен порядок запросов")

    codes = [item[2] for item in ordered]
    report(f"По очереди: {n+1}, {n+2} → {codes[:2]}. В обратном порядке: {n+4}, {n+3} → {codes[2:]}")
    if codes != [200, 200, 200, 409]:
        sys.exit("Неверная проверка соседних чисел")

    report("Одновременно: " + ", затем ".join(
        f"{x} → {status} (X-Order={order})" for order, x, status, _ in pair))
    second = 200 if pair[0][1] == n + 5 else 409
    if pair[0][2] != 200 or pair[1][2] != second:
        sys.exit("Ответы соседей не совпадают с порядком у брокера")

    # в stdout только числа для сверки с PostgreSQL
    rows = [n, n + 1, n + 2, n + 4]
    if second == 200:
        rows.append(n + 5)
    print(*rows, n + 6, sep=",")


if len(sys.argv) not in (3, 4):
    sys.exit("python3 race.py URL число [URL_второго_входа]")
try:
    n = int(sys.argv[2])
    count = int(os.getenv("RACE_COUNT", "24"))
    urls = [urlsplit(s) for s in [sys.argv[1], *sys.argv[3:]]]
    if not 0 <= n <= 94 or not 2 <= count <= 1000:
        sys.exit("Начальное число от 0 до 94, RACE_COUNT от 2 до 1000")
    if any(u.scheme != "http" or not u.hostname for u in urls):
        sys.exit("Нужен адрес http")
    check()
except Exception as error:
    sys.exit(f"Проверка прервалась: {error}")
