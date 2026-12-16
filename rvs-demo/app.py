import asyncio
import os

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

app = FastAPI()
host = os.getenv("BROKER_HOST", "broker")
port = int(os.getenv("BROKER_PORT", "9000"))


class IncrementRequest(BaseModel):
    number: int = Field(strict=True, ge=0, le=100)


async def ask(message):
    # пока ждём ответ, этот же процесс может принять другой запрос
    try:
        async with asyncio.timeout(30):
            reader, writer = await asyncio.open_connection(host, port)
            try:
                writer.write(f"{message}\n".encode())
                await writer.drain()
                reply = (await reader.readline()).decode().strip()
            finally:
                writer.close()
    except OSError:
        reply = ""
    if not reply or reply == "busy":
        raise HTTPException(503, "Брокер недоступен или очередь заполнена")
    return reply


@app.get("/health")
async def health():
    if await ask("ping") != "pong":
        raise HTTPException(503, "Нет ответа от брокера")
    return {"status": "ok", "max_number": 100}


@app.post("/increment")
async def handle_increment(request: IncrementRequest, response: Response):
    n = request.number
    # обе копии api обращаются к одному брокеру. сами в базу ничего не пишут
    order, status = (await ask(n)).split()
    headers = {"X-Order": order}  # номер запроса у брокера с момента запуска
    if status == "ok":
        response.headers.update(headers)
        return {"result": n + 1}

    reason = "Это число уже поступало" if status == "duplicate" else "Уже обработано число на 1 больше"
    print(f"order={order} n={n} {reason}", flush=True)
    raise HTTPException(409, reason, headers=headers)
