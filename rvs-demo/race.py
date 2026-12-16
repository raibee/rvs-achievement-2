import json
import sys
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from threading import Barrier
from urllib.parse import urlsplit

if len(sys.argv) != 3:
    sys.exit("python3 race.py http://127.0.0.1:30083/increment 10")
url = urlsplit(sys.argv[1])
n = int(sys.argv[2])
if url.scheme != "http" or not url.hostname or not 0 <= n <= 95:
    sys.exit("Нужен адрес http и стартовое число от 0 до 95")


def send(number, start):
    conn = HTTPConnection(url.hostname, url.port, timeout=40)
    try:
        # ждем, пока все потоки будут готовы, и отправляем запросы вместе
        start.wait(timeout=25)
        conn.request("POST", url.path, json.dumps({"number": number}),
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        data = json.loads(response.read())
        if response.status == 200 and type(data.get("result")) is int and data["result"] == number + 1:
            return 200
        if response.status == 409 and isinstance(data.get("detail"), str) and data["detail"].strip():
            return 409
        sys.exit(f"Ошибка для {number}: HTTP {response.status}, {data}")
    finally:
        conn.close()


def run(numbers):
    start = Barrier(len(numbers))
    with ThreadPoolExecutor(len(numbers)) as pool:
        return list(pool.map(lambda x: send(x, start), numbers))


# выбираю свободный участок от n до n+6, проверяется и следующее число
try:
    same = run([n] * 12)
    print(f"12 раз отправил {n}: принято {same.count(200)}, отказов {same.count(409)}")
    if same.count(200) != 1:
        sys.exit("Должен пройти ровно один запрос")

    # если первым записали большее число, меньшее уже не пройдет
    pair = run([n + 2, n + 3])
    print(f"Параллельно: {n+2} → {pair[0]}, {n+3} → {pair[1]}")
    if pair not in ([200, 200], [409, 200]):
        sys.exit("Недопустимый результат для соседних чисел")

    ordered = run([n + 5]) + run([n + 4])
    print(f"По очереди: {n+5} → {ordered[0]}, потом {n+4} → {ordered[1]}")
    if ordered != [200, 409]:
        sys.exit("После большего числа меньшее должно получить 409")
except Exception as error:
    sys.exit(f"Проверка прервалась: {error}")

codes = same + pair + ordered
print(f"Всего {len(codes)} запросов, HTTP 200: {codes.count(200)}, HTTP 409: {codes.count(409)}")
print(f"Ожидаю в базе {codes.count(200)} новых строк в диапазоне {n}–{n+5}")
