# Сага: заказ и резерв

Распределённой транзакции между сервисами нет. Вместо неё — последовательность шагов, у каждого
шага есть **компенсация** (действие, отменяющее эффект).

## Сценарий 1: всё хорошо

```
клиент            order-service                 Kafka                inventory-service
  │ POST /orders        │                          │                        │
  ├────────────────────►│                          │                        │
  │                     │ 1. save Order PENDING    │                        │
  │                     │ 2. outbox order.created  │                        │
  │◄── 201 PENDING ─────┤                          │                        │
  │                     │                          ├── order.created ──────►│
  │                     │                          │                        │ 3. reserve stock
  │                     │                          │◄── stock.reserved ─────┤
  │                     │ 4. Order → RESERVED       │                        │
  │ GET /orders/101     │                          │                        │
  ├────────────────────►│                          │                        │
  │◄── RESERVED ────────┤                          │                        │
```

## Сценарий 2: склад отказал

```
order-service                 Kafka                inventory-service
     │                          │                        │
     │                          ├── order.created ──────►│
     │                          │                        │ не хватило остатка
     │                          │◄── stock.rejected ─────┤
     │ Order → CANCELLED         │                        │
     │ outbox order.cancelled    │                        │
```

Компенсация здесь не нужна: резерв не создавался.

## Сценарий 3: клиент отменил после резерва

```
order-service                 Kafka                inventory-service
     │ Order → CANCELLING        │                        │
     │ outbox order.cancelled    │                        │
     │                          ├── order.cancelled ─────►│
     │                          │                        │ release reservation
     │                          │◄── reservation.released┤
     │ Order → CANCELLED         │                        │
```

## Сценарий 4: склад не ответил (таймаут саги)

Заказ висит в PENDING. Раз в 10 секунд джоб ищет заказы, у которых `deadline_at < now()`
и статус PENDING, и переводит их в CANCELLING + публикует `order.cancelled`.

Почему 30 секунд: дольше — пользователь уходит; меньше — склад не успевает под нагрузкой.

## Сценарий 5: склад ответил, но заказ уже отменён

Гонка: клиент отменил в момент, когда `stock.reserved` уже в пути.

- order-service, получив `stock.reserved` для отменённого заказа, **не меняет статус**, но
  публикует `order.cancelled` (повторно — это безопасно, обработка идемпотентна);
- inventory-service на `order.cancelled` освобождает резерв, если он ACTIVE.

Правило: **побеждает отмена**. Резерв всегда можно освободить, «зависший» резерв — нельзя.

## Идемпотентность на каждом шаге

| Шаг | Как защищён |
|---|---|
| POST /orders | Idempotency-Key + таблица ключей |
| order.created | consumer: `processed_events(event_id)` + unique(order_id) на резерве |
| stock.reserved | order-service: проверка «статус ещё PENDING» |
| stock.rejected | то же |
| order.cancelled | inventory: освобождение только если резерв ACTIVE |
| reservation.released | order: переход только из CANCELLING |

## Матрица отказов

| Что упало | Что видит пользователь | Что делает система |
|---|---|---|
| inventory недоступен | заказ PENDING | через 30 с — CANCELLED |
| Kafka недоступна | заказ PENDING | outbox копит события, отправит позже |
| order-service упал после записи | заказ PENDING | после рестарта outbox отправит событие |
| inventory упал после резерва, до ответа | заказ PENDING | таймаут → отмена → резерв освободится по order.cancelled |
| consumer упал на обработке | — | Kafka переотправит, `processed_events` не даст двойного эффекта |

## Чего в саге нет

- оплаты (следующий шаг: payment-service, компенсация — возврат);
- частичного резерва (всё или ничего);
- приоритетов заказов.
