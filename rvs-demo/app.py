import psycopg #через него питон общается с PostgreSQL
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI()


class IncrementRequest(BaseModel):
    number: int = Field(ge=0, le=100) #от 0 до 100 включительно


def reject(reason):
    print(reason, flush=True) #причина в логах
    raise HTTPException(409, reason) #и у клиента


@app.post("/increment")
async def handle_increment(request: IncrementRequest):
    n = request.number
    #адрес и пароль берем из переменных окружения
    #пока ждем бд, питон может обрабатывать другие запросы
    async with await psycopg.AsyncConnection.connect() as conn:
        #для соседних чисел результат должен быть как при обработке по очереди
        await conn.set_isolation_level(psycopg.IsolationLevel.SERIALIZABLE)
        for _ in range(5):
            try:
                async with conn.transaction():
                    #если прислали 7, проверяем была ли 8 и сразу пробуем записать 7
                    #две семерки не пройдут из-за PRIMARY KEY в schema.sql
                    cur = await conn.execute("""
                        INSERT INTO processed_numbers (n)
                        SELECT %s WHERE NOT EXISTS (
                            SELECT 1 FROM processed_numbers WHERE n = %s
                        )
                        ON CONFLICT (n) DO NOTHING
                        RETURNING n
                    """, (n, n + 1))
                    if await cur.fetchone() is not None:
                        return {"result": n + 1} #в базу записали 7, клиенту отдали 8

                    #если ничего не записали, уточняем причину отказа
                    cur = await conn.execute("SELECT 1 FROM processed_numbers WHERE n = %s", (n,))
                    if await cur.fetchone():
                        reject("Это число уже поступало")
                    reject("Уже обработано число на 1 больше")
            except psycopg.errors.SerializationFailure:
                #бд отменила попытку из-за параллельной записи, пробуем заново
                continue
    raise HTTPException(503, "Повторите запрос")
