# inventory-service

## Что делает

- Я, как покупатель, хочу видеть, есть ли товар в наличии.
- Я, как система, хочу зарезервировать товар под заказ.
- Я, как система, хочу освободить резерв, если заказ отменён.
- Я, как администратор, хочу пополнять остатки.

## Сущности

| Сущность | id | Ключевые поля |
|---|---|---|
| Product | bigint | sku, name, price, active |
| Stock | product_id (PK) | available, reserved, version |
| Reservation (корень) | bigint | order_id (unique), status, created_at, released_at |
| ReservationItem (часть) | bigint | reservation_id, product_id, quantity |

Stock — отдельный агрегат: он меняется атомарно и не зависит от резерва. Reservation — свой
агрегат: у него один корень и позиции.

## Связи

| Кто | С кем | Тип | Кто главный |
|---|---|---|---|
| Stock | Product | один-к-одному | Product |
| ReservationItem | Reservation | много-к-одному | Reservation |
| Reservation | Order | внешняя ссылка (order_id) | order-service |

## Инварианты

1. `available >= 0` и `reserved >= 0`.
2. На один заказ — не больше одной резервации (unique order_id).
3. Сумма зарезервированного не больше суммы доступного.
4. Освобождение резерва идемпотентно: повтор не меняет остатки второй раз.

## Состояния резервации

| Из | Действие | В | Условие |
|---|---|---|---|
| — | order.created | ACTIVE | хватило остатков |
| — | order.created | REJECTED | не хватило остатков |
| ACTIVE | order.cancelled | RELEASED | — |
| ACTIVE | order.confirmed | CONFIRMED | резерв закреплён |

## Взаимодействия

| Кто | Кого | Звонок/письмо | Почему |
|---|---|---|---|
| inventory | order | письмо stock.reserved / stock.rejected | ответ на order.created |
| inventory | order | письмо reservation.released | подтверждение компенсации |
| order | inventory | звонок GET /availability | чтение остатков |

## Ключевой алгоритм резерва

```sql
update stock
set available = available - :qty,
    reserved  = reserved  + :qty,
    version   = version + 1
where product_id = :productId
  and available >= :qty;
```

Одна атомарная операция: если строк обновлено 0 — товара не хватило, резерв отклоняется.
Никаких «прочитали, потом записали» — это гонка.

## Нагрузка

- RPS: 200 (события) + 500 (чтение остатков)
- p99: 50 мс на обработку события
- потеря события резерва: недопустима
