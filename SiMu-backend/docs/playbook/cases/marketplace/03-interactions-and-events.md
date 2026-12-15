# А7–А8: взаимодействия и контракты

## Матрица «звонок или письмо»

| Кто → Кого | Нужен ответ сейчас | Меняет чужие данные | Потеря недопустима | Решение |
|---|---|---|---|---|
| order → catalog | да (цена и название) | нет | нет | **звонок** GET /products/{id} |
| order → inventory | нет | да | да | **письмо** order.created |
| order → payment | нет | да | да | **письмо** order.created (подписка) |
| inventory → catalog | нет | нет | нет | **письмо** stock.changed (read model) |
| все → notification | нет | нет | нет | **письмо** (подписка на события) |
| gateway → все | да | — | — | **звонок** (маршрутизация) |

Правило А7 соблюдено: синхронно — только чтение, которое нужно пользователю прямо сейчас.

## Каталог событий

Ключ партиции везде — `orderId`, кроме товарных событий (`productId`).

| Событие | Издатель | Потребители | Ключ |
|---|---|---|---|
| user.registered | identity | notification | userId |
| user.blocked | identity | order, catalog | userId |
| product.updated | catalog | notification, search (read model) | productId |
| order.created | order | inventory, payment, notification | orderId |
| order.cancelled | order | inventory, payment, notification | orderId |
| order.confirmed | order | notification | orderId |
| stock.reserved | inventory | order, catalog | orderId |
| stock.rejected | inventory | order | orderId |
| stock.released | inventory | order | orderId |
| stock.changed | inventory | catalog (read model) | productId |
| payment.authorized | payment | order, notification | orderId |
| payment.failed | payment | order | orderId |
| payment.refunded | payment | inventory, notification | orderId |

## Контракты API (сводка)

| Сервис | Публичные эндпоинты | Внутренние |
|---|---|---|
| identity | /auth/signup, /auth/signin, /auth/me | /internal/users/{id}/block |
| catalog | GET /products, GET /products/{id} | POST /internal/products |
| inventory | — | GET /internal/stock, POST /internal/stock |
| order | POST /orders, GET /orders/{id}, GET /me/orders, POST /orders/{id}/cancel | — |
| payment | GET /payments/{id} | POST /internal/payments |
| notification | — | — |

## Правила контрактов

1. Публичное API только через gateway, внутреннее — через `X-Internal-Token`.
2. У каждого события есть `eventId`, `eventType`, `version`, `occurredAt`, `aggregateId`.
3. Новые поля в событиях — только опциональные.
4. Никаких Entity в событиях и ответах.
