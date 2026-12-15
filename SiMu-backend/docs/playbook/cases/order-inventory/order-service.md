# order-service

## Что делает

- Я, как покупатель, хочу оформить заказ, чтобы получить товар.
- Я, как покупатель, хочу видеть статус заказа, чтобы понимать, что происходит.
- Я, как покупатель, хочу отменить заказ, пока его не собрали.
- Я, как покупатель, хочу видеть список своих заказов.

## Сущности

| Сущность | id | Ключевые поля |
|---|---|---|
| Order (корень) | bigint | user_id, status, total_amount, currency, reservation_id, deadline_at |
| OrderItem (часть агрегата) | bigint | order_id, product_id, quantity, price |

Order и OrderItem — один агрегат: позиции не существуют без заказа, сумма заказа равна сумме
позиций.

## Связи

| Кто | С кем | Тип | Кто главный |
|---|---|---|---|
| OrderItem | Order | много-к-одному (часть агрегата) | Order |
| Order | User | внешняя ссылка | auth-service |
| Order | Reservation | внешняя ссылка (только id) | inventory-service |

## Инварианты

1. Сумма заказа = сумма (цена × количество) по позициям.
2. Нельзя отменить заказ в статусе CONFIRMED.
3. У заказа не больше одной активной резервации.
4. Переходы статусов только из таблицы ниже.

## Состояния

| Из | Действие | В | Условие |
|---|---|---|---|
| — | создать | PENDING | есть позиции, остатки проверены |
| PENDING | stock.reserved | RESERVED | резерв получен |
| PENDING | stock.rejected | CANCELLED | склад отказал |
| PENDING | таймаут 30 с | CANCELLING | ответ не пришёл |
| RESERVED | confirm (оплата) | CONFIRMED | оплата прошла |
| RESERVED | отмена клиентом | CANCELLING | до сборки |
| CANCELLING | reservation.released | CANCELLED | склад освободил |
| CONFIRMED | — | — | терминальное |

## Взаимодействия

| Кто | Кого | Звонок/письмо | Почему |
|---|---|---|---|
| order | inventory | звонок GET /availability | нужен ответ сейчас |
| order | inventory | письмо order.created | резерв меняет данные, ждать нельзя |
| order | inventory | письмо order.cancelled | компенсация |
| order | notification | письмо order.confirmed / order.cancelled | уведомления |

## Контракты (кратко)

| Метод | Адрес | Ответ |
|---|---|---|
| POST | /api/v1/orders | 201, статус PENDING |
| GET | /api/v1/orders/{id} | 200 / 404 |
| GET | /api/v1/me/orders?cursor | список |
| POST | /api/v1/orders/{id}/cancel | 202 |

Полные схемы — в [contracts.md](contracts.md).

## Нагрузка

- RPS: 100 в пике
- p99: 200 мс на создание (без ожидания склада)
- заказов в год: 1 млн
- потеря события резерва: недопустима
