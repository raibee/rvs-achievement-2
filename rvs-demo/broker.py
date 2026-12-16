import asyncio
import os

import psycopg

# обе копии api отправляют числа сюда. очередь одна на весь сервис
queue = asyncio.Queue(maxsize=2048)


def decide(numbers, seen):
    """Идём в порядке попадания в очередь. В базу пойдут только принятые числа."""
    accepted = []
    replies = []
    for n in numbers:
        if n in seen:
            replies.append("duplicate")
        elif n + 1 in seen:
            replies.append("next")
        else:
            seen.add(n)  # вторая семёрка в этой же пачке уже увидит первую
            accepted.append(n)
            replies.append("ok")
    return accepted, replies


async def consume(db):
    # этот цикл запускаем один раз. только он пишет в processed_numbers
    position = 0
    while True:
        batch = [await queue.get()]
        while not queue.empty() and len(batch) < 128:
            batch.append(queue.get_nowait())

        # от 0 до 100 всего 101 вариант. читаем сразу все, в том числе после рестарта
        rows = await db.execute("SELECT n FROM processed_numbers")
        seen = {row[0] for row in await rows.fetchall()}
        accepted, replies = decide([n for n, _ in batch], seen)

        if accepted:
            # unnest разворачивает список в строки. повторов в нём уже нет
            await db.execute(
                "INSERT INTO processed_numbers (n) SELECT unnest(%s::integer[])",
                (accepted,),
            )

        # autocommit включён. успех отдаём только после записи всей пачки
        for (_, future), reply in zip(batch, replies):
            position += 1
            if not future.done():
                future.set_result(f"{position} {reply}\n")
        print(f"order={position} requests={len(batch)} inserted={accepted}", flush=True)


async def receive(reader, writer):
    try:
        # одно соединение на один запрос, в строке только число
        async with asyncio.timeout(25):
            line = await reader.readline()
            if not line:  # проверка TCP от Kubernetes
                return
            if line == b"ping\n":
                writer.write(b"pong\n")
            elif line.strip().isdigit() and 0 <= int(line) <= 100:
                answer = asyncio.get_running_loop().create_future()
                try:
                    queue.put_nowait((int(line), answer))
                    writer.write((await answer).encode())
                except asyncio.QueueFull:
                    writer.write(b"busy\n")
            await writer.drain()
    except (TimeoutError, ConnectionError, ValueError):
        pass  # клиент ушёл или прислал неверную строку
    finally:
        writer.close()


async def main():
    # PGHOST, PGDATABASE, PGUSER, PGPASSWORD теперь нужны только брокеру
    async with await psycopg.AsyncConnection.connect(autocommit=True, connect_timeout=5) as db:
        await db.execute("SELECT n FROM processed_numbers LIMIT 0")
        port = int(os.getenv("BROKER_PORT", "9000"))
        async with await asyncio.start_server(receive, "0.0.0.0", port, limit=64):
            await consume(db)


if __name__ == "__main__":
    asyncio.run(main())
