# API Documentation

Документация REST API ArenaGo sandbox. В проекте AlphaForge все вызовы инкапсулированы в **`alphaforge/brokers/arenago.py`** — другие модули не должны делать HTTP к `arenago.ru`.

| Endpoint | Метод `ArenaGoBroker` |
|----------|------------------------|
| `POST /api/submit_order` | `place_order()` |
| `GET /api/trades/<portfolio>` | `get_market_data()` (история сделок → свечи) |
| `GET /api/positions/<portfolio>` | `get_portfolio()`, `get_market_data()` |
| `GET /api/bots` | `_cash_for_bot()` внутри `get_portfolio()` |

Конфиг бота: `configs/arenago.yaml` (`bot`, `portfolio`, `api_key_env`).  
Тесты без сети: `tests/test_arenago_broker.py` (httpx `MockTransport`).

---

## Аутентификация

Для работы с API необходимо получить токен.

### Как получить API Token

1. Войдите в профиль трейдера
2. В боковом меню найдите раздел **API Token Generation**
3. Нажмите **Generate New Token**
4. Скопируйте токен и сохраните его.
   Токен действует **1 год**

### Заголовки запроса

```http
Content-Type: application/json
Authorization: your_token
```

---

# Методы API

## 1. Отправка рыночной заявки

### Endpoint

```http
POST /api/submit_order
```

### Описание

Отправляет рыночную заявку по текущей рыночной цене.

### Параметры

| Параметр    | Тип     | Описание                                  |
| ----------- | ------- | ----------------------------------------- |
| `direction` | string  | `"B"` — покупка, `"S"` — продажа          |
| `secid`     | string  | Тикер инструмента (`SBER`, `LKOH` и т.д.) |
| `quantity`  | integer | Количество                                |
| `bot`       | string  | Название бота / портфеля                  |

### Пример cURL

```bash
curl -X POST "https://arenago.ru/api/submit_order" \
  -H "Content-Type: application/json" \
  -H "Authorization: your_token" \
  -d '{
    "direction": "B",
    "secid": "SBER",
    "quantity": 10,
    "bot": "MyTradingBot"
  }'
```

### Пример Python

```python
import requests

url = "https://arenago.ru/api/submit_order"

payload = {
    "direction": "B",
    "secid": "SBER",
    "quantity": 10,
    "bot": "MyTradingBot"
}

headers = {
    "Content-Type": "application/json",
    "Authorization": "your_token"
}

response = requests.post(url, json=payload, headers=headers)

print(response.json())
```

### Успешный ответ

```json
{
  "success": true,
  "message": "Trade submitted successfully",
  "order_value": 1269.4,
  "price": 126.94,
  "quantity": 1,
  "remaining_cash": 429371.46
}
```

### Ошибки

```json
{"error": "ERROR: MARKET CLOSED"}
```

Торговые часы: `00:00 - 23:50 MSK`

```json
{"error": "ERROR: NOT VALID SECID"}
```

Инструмент недоступен.

```json
{"error": "ERROR: INSUFFICIENT CASH"}
```

Недостаточно средств.

```json
{"error": "ERROR: BOT {bot_name} HAS REACHED DAILY TRADE LIMIT"}
```

Превышен лимит — 1000 сделок в день.

---

## 2. Получение сделок

### Endpoint

```http
GET /api/trades/<portfolio>
```

### Описание

Возвращает сделки за текущий день для указанного портфеля.

### Параметры URL

| Параметр    | Описание          |
| ----------- | ----------------- |
| `portfolio` | Название портфеля |

### Пример Python

```python
import requests

portfolio = "MyBot"

url = f"https://arenago.ru/api/trades/{portfolio}"

headers = {
    "Authorization": "your_token"
}

response = requests.get(url, headers=headers)

trades = response.json()

for trade in trades:
    print(
        f"{trade['tradedate']} {trade['tradetime']}: "
        f"{trade['direction']} {trade['secid']} "
        f"x{trade['quantity']} @ {trade['price']} "
        f"by {trade['bot']}"
    )
```

---

## 3. Получение открытых позиций

### Endpoint

```http
GET /api/positions/<portfolio>
```

### Описание

Возвращает открытые позиции для указанного портфеля.

### Параметры URL

| Параметр    | Описание          |
| ----------- | ----------------- |
| `portfolio` | Название портфеля |

### Пример Python

```python
import requests

portfolio = "MyBot"

url = f"https://arenago.ru/api/positions/{portfolio}"

headers = {
    "Authorization": "your_token"
}

response = requests.get(url, headers=headers)

positions = response.json()

for pos in positions:
    print(
        f"{pos['secid']}: "
        f"{pos['position']} lots "
        f"@ avg {pos['average_price']} "
        f"(bot: {pos['bot']})"
    )
```

---

## 4. Получение списка ботов

### Endpoint

```http
GET /api/bots
```

### Описание

Возвращает список ботов пользователя.

### Пример Python

```python
import requests

url = "https://arenago.ru/api/bots"

headers = {
    "Authorization": "your_token"
}

response = requests.get(url, headers=headers)

bots = response.json()

for bot in bots:
    print(f"Bot: {bot['name']}")
    print(f"Cash: {bot['cash_balance']:,.2f} RUB")
```

---

# Общая информация

## Базовый URL

```http
https://arenago.ru
```

## Формат данных

API использует JSON.

## Авторизация

Во всех запросах передавайте токен в заголовке:

```http
Authorization: your_token
```

## Ограничения

* Лимит: **1000 сделок в день на одного бота**
* Торговые часы: **00:00 – 23:50 MSK**
