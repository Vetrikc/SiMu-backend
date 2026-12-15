# Проверка на живом PostgreSQL 16

Схемы [schema-order.sql](schema-order.sql) и [schema-inventory.sql](schema-inventory.sql) применены
к двум отдельным базам. Ниже — фактические результаты.

## 1. Гонка за последний товар

Два параллельных запроса одновременно пытаются зарезервировать последнюю единицу:

```sql
update stock
set available = available - 1, reserved = reserved + 1, version = version + 1
where product_id = 1 and available >= 1
returning available;
```

Результат:

```
job1: UPDATE 1   (available стал 0)
job2: UPDATE 0   (условие available >= 1 уже не выполнено)
итог:  available = 0, reserved = 1
```

Один атомарный UPDATE вместо «прочитали → проверили → записали» — гонки нет.

## 2. Один резерв на заказ

```
insert into reservations (order_id) values (101);  -- INSERT 0 1
insert into reservations (order_id) values (101);
ERROR: duplicate key value violates unique constraint "reservations_order_id_key"
```

Повторная обработка `order.created` не создаст второй резерв, даже если consumer упал и
перечитал сообщение.

## 3. Повтор события не даёт двойного эффекта

```
insert into processed_events (event_id, ...) values ('0190f3a1-...');  -- INSERT 0 1
insert into processed_events (event_id, ...) values ('0190f3a1-...');
ERROR: duplicate key value violates unique constraint "processed_events_pkey"
```

## 4. Джоб таймаута использует частичный индекс

```
explain select id from orders where status = 'PENDING' and deadline_at < now();

Index Scan using ix_orders_deadline_pending on orders
  Index Cond: (deadline_at < now())
```

Индекс `where status = 'PENDING'` содержит только зависшие заказы, а не всю таблицу.

## 5. Что не проверялось

- реальная Kafka и consumer (нужен брокер);
- таймаут саги в динамике (нужен запущенный джоб);
- отказ inventory между резервом и ответом (сценарий 5) — проверяется только сквозным тестом.
