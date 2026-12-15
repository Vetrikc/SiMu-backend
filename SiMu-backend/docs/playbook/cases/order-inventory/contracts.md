# Контракты: API и события

## order-service API

| Метод | Путь | Вход | Успех | Ошибки | Идемпотентность |
|---|---|---|---|---|---|
| POST | /api/v1/orders | items[{productId, quantity}], Idempotency-Key | 201 OrderResponse | 400, 401, 409 | по ключу |
| GET | /api/v1/orders/{id} | — | 200 OrderResponse | 404 | — |
| GET | /api/v1/me/orders | cursor, limit | 200 Page | 400 | — |
| POST | /api/v1/orders/{id}/cancel | reason | 202 | 404, 409 | — |

OrderResponse:

```json
{
  "id": 101,
  "status": "PENDING",
  "totalAmount": 24.50,
  "currency": "BYN",
  "items": [{"productId": 5, "quantity": 2, "price": 12.25}],
  "createdAt": "2026-02-01T10:00:00Z"
}
```

Статусы: PENDING, RESERVED, CONFIRMED, CANCELLING, CANCELLED.

## inventory-service API (только внутренний)

| Метод | Путь | Вход | Успех | Ошибки |
|---|---|---|---|---|
| GET | /internal/availability?productIds=1,2 | — | 200 [{productId, available}] | 400 |
| POST | /internal/products | name, sku, price, quantity | 201 | 400, 409 |

Внутренний API защищён `X-Internal-Token`, наружу не публикуется.

## События

Топики:
- `shop.order.events` — публикует order-service, читает inventory-service (и notification).
- `shop.inventory.events` — публикует inventory-service, читает order-service.

Ключ партиции всех событий — **orderId** (порядок внутри заказа гарантирован).

Версия схемы — в заголовке `event-version`; новые поля только опциональные.

### order.created (order → inventory)

```json
{
  "eventId": "0190f3a1-7c2e-7b3a-9d1f-2c4b6a8e0f11",
  "eventType": "order.created",
  "version": 1,
  "occurredAt": "2026-02-01T10:00:00Z",
  "orderId": 101,
  "userId": 7,
  "items": [{"productId": 5, "quantity": 2}]
}
```

### stock.reserved (inventory → order)

```json
{
  "eventId": "0190f3a2-...",
  "eventType": "stock.reserved",
  "version": 1,
  "occurredAt": "2026-02-01T10:00:01Z",
  "orderId": 101,
  "reservationId": 5001
}
```

### stock.rejected (inventory → order)

```json
{
  "eventId": "0190f3a3-...",
  "eventType": "stock.rejected",
  "version": 1,
  "occurredAt": "2026-02-01T10:00:01Z",
  "orderId": 101,
  "reason": "NOT_ENOUGH_STOCK",
  "productId": 5
}
```

### order.cancelled (order → inventory)

```json
{
  "eventId": "0190f3a4-...",
  "eventType": "order.cancelled",
  "version": 1,
  "occurredAt": "2026-02-01T10:01:00Z",
  "orderId": 101,
  "reason": "CLIENT_REQUEST"
}
```

### reservation.released (inventory → order)

```json
{
  "eventId": "0190f3a5-...",
  "eventType": "reservation.released",
  "version": 1,
  "occurredAt": "2026-02-01T10:01:01Z",
  "orderId": 101,
  "reservationId": 5001
}
```

## Правила контрактов между сервисами

1. **Нельзя менять смысл существующего поля.** Только добавлять новые опциональные.
2. **Удаление поля** — через версию: v2 + период, когда читают обе.
3. **Событие — факт, а не команда.** `order.created` не значит «зарезервируй», это значит
   «заказ создан». Получатель сам решает, что делать.
4. **Никаких Entity в событиях.** Только плоские поля, нужные получателю.
