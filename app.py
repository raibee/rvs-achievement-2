import psycopg 


# Возвращает число n, увеличенное на единицу
def increment(n):
    return n+1

def save_number(conn, n): #conn - соедиенение с базой, открытое
    #добавляем в таблицу одну строку с нашим числом
    conn.execute ("INSERT INTO processed_numbers (n) VALUES (%s)", (n,))#отправка команды, 
    #INSERT INTO добавить строку в таблицу
    # (n) список столбцов  которые запорлняем
    # Values (%s) - значения которые пишем, s - насколько понял место для числа
    # n - переменная, которую грузим на место s

# Выдает ошибку, если среди обработанных чисел уже есть n или n+1
def check_number (n, processed): #processed - это уже обработанный числа (множество)
    if n in processed:
        raise ValueError ("Это число уже поступало")
    if n+1 in processed:
        raise ValueError ("уже обработано число на единицу болше")

#та же тема, только для бд
def check_number_db(conn, n):
    #ищем в таблце два числа за один запрос
    result = conn.execute(
        "SELECT n FROM processed_numbers WHERE n IN (%s, %s)",
        (n,n+1) # первое значения для первого %s, второе для второго
    )
    rows = result.fetchall() #забираем все строки, которые нашла база

    if (n,) in rows:
        raise ValueError("Это число уже поступало")
    if (n+1,) in rows:
        raise ValueError("Уже обработано число на 1 больше")

# Проверяет число, запоминает его и возвращает n + 1, это была первая версия
# def process_number(n, processed):
#     check_number(n, processed)
#     processed.add(n) #add - это множества, тут мы добавляем число в него
#     return increment(n)

def process_number(conn,n):
    #если два запроса пришли сразу, пусть проверяют и пишут по очереди
    conn.execute("LOCK TABLE processed_numbers IN SHARE ROW EXCLUSIVE MODE")

    check_number_db(conn,n) #если число не подойдет выйдет ошибка
    save_number(conn,n) # запись
    return increment(n)

from fastapi import FastAPI, HTTPException #импортировали класс Фастапи, чтобы создать приложение
#HTTPException для возврата ошибки клиенту

app = FastAPI() #создали приложение, к которому мы привяжем адрес /increment; условно скажем фастапи, какую фукнкцию вызвать, когда придет запрос

from pydantic import BaseModel, Field # берем готовый класс для проверки данных
#Field задает ограничения

N=100 #верхняя граница, ее взяли по условию от 0 до N

class IncrementRequest (BaseModel): #описываем, что ждем от клиента, условный шаблон
    number: int = Field (ge=0, le = N) #ждем поле number в формате инт

processed = set() #создаем пустое множество, запоминаем обработанные числа, пока работает сервер

@app.post("/increment") #когда клиент отправит POST на /increment, FastAPI вызовит функцию ниже
async def handle_increment (request: IncrementRequest):
    n = request.number #дотсаем число из запроса

    try:
        # result = process_number(n, processed) # передаем число и множество в функцию - ЭТО СТАРАЯ ВЕРСИЯ
        with psycopg.connect(host="127.0.0.1", dbname="achievement2", user="postgres") as conn: #открытие сокедиенения на время обработки запроса
            result = process_number(conn,n)
    except ValueError as error: #сюда, если ошибка
        print(error) # причина ошибки
        raise HTTPException(status_code=409, detail=str(error)) #отправка причины клиенту

    return {"result": result} 
