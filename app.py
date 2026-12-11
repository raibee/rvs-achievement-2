# Возвращает число n, увеличенное на единицу
def increment(n):
    return n+1

# Выдает ошибку, если среди обработанных чисел уже есть n или n+1
def check_number (n, processed): #processed - это уже обработанный числа (множество)
    if n in processed:
        raise ValueError ("Это число уже поступало")
    if n+1 in processed:
        raise ValueError ("уже обработано число на единицу болше")

# Проверяет число, запоминает его и возвращает n + 1
def process_number(n, processed):
    check_number(n, processed)
    processed.add(n) #add - это множества, тут мы добавляем число в него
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
        result = process_number(n, processed) # передаем число и множество в функцию
    except ValueError as error: #сюда, если ошибка
        print(error) # причина ошибки
        raise HTTPException(status_code=409, detail=str(error)) #отправка причины клиенту

    return {"result": result} 
