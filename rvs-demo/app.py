import psycopg #через него питон общается с PostgreSQL
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI() #вот этот app запускает uvicorn


class IncrementRequest(BaseModel):
    number: int = Field(ge=0, le=100) #от 0 до 100 включительно


def reject(reason):
    print(reason, flush=True) #flush чтобы сразу увидеть причину в логах
    raise HTTPException(409, reason) #то же самое у клиента


@app.post("/increment") #сюда шлем POST с числом, например {"number": 7}
def handle_increment(request: IncrementRequest):
    n = request.number #достаем число из запроса

    #раньше тут был 127.0.0.1, теперь адрес бд берем из PGHOST
    with psycopg.connect() as conn: #conn - открытое соединение с бд
        #допустим пришли две семерки сразу
        #оба процесса могут проверить бд, пока ни один еще не записал 7. вот тут гонка
        #блокируем всю таблицу до проверки. второй с такой же блокировкой ждет
        conn.execute("LOCK TABLE processed_numbers IN SHARE ROW EXCLUSIVE MODE")

        #за один запрос ищем и 7 и 8. на место первого %s пойдет n, второго n+1
        rows = conn.execute(
            "SELECT n FROM processed_numbers WHERE n IN (%s, %s)", (n, n + 1)
        ).fetchall() #забираем все строки, которые нашла бд

        if (n,) in rows: #если нашли только 7, то в rows будет [(7,)]
            reject("Это число уже поступало")
        if (n + 1,) in rows: #если 8 уже была, то 7 тоже нельзя по условию
            reject("Уже обработано число на 1 больше")

        #в бд пишем именно 7
        conn.execute("INSERT INTO processed_numbers (n) VALUES (%s)", (n,))

    #вышли из with без ошибки, бд сохранила изменения и сняла блокировку
    #при ошибке изменения откатятся и блокировка тоже снимется
    return {"result": n + 1} #а клиенту отдаем 8
