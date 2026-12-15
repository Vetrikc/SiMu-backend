# Проверка на живой PostgreSQL 16

Схема из [schema.sql](schema.sql) применена к пустой базе. Ниже — фактические результаты.

## 1. Ограничение пересечений работает

```
insert into bookings (room_id, user_id, starts_at, ends_at)
values (1, 8, '2026-02-01 10:30+00', '2026-02-01 11:30+00');

ERROR:  conflicting key value violates exclusion constraint "ex_bookings_room_period"
DETAIL: Key (room_id, tstzrange(starts_at, ends_at, '[)'::text))=
        (1, ["2026-02-01 10:30:00+00","2026-02-01 11:30:00+00"))
        conflicts with existing key
        (1, ["2026-02-01 10:00:00+00","2026-02-01 11:00:00+00")).
```

Что это значит: гонка двух одновременных бронирований невозможна на уровне БД. Проверка в коде
(«сначала SELECT, потом INSERT») такой гарантии не даёт.

## 2. Соседние интервалы не конфликтуют

```
insert into bookings (...) values (1, 8, '2026-02-01 11:00+00', '2026-02-01 12:00+00');
INSERT 0 1
```

Полуоткрытый интервал `'[)'` — бронь 10:00–11:00 и 11:00–12:00 не пересекаются.

## 3. Отменённая бронь освобождает слот

```
update bookings set status='CANCELLED', cancelled_at=now() where id=1;
UPDATE 1

insert into bookings (...) values (1, 9, '2026-02-01 10:15+00', '2026-02-01 10:45+00');
INSERT 0 1
```

Частичный индекс `where (status = 'ACTIVE')` исключает отменённые из проверки.

## 4. Запросы используют индексы

Брони комнаты за период:

```
Index Scan using ix_bookings_room_start on bookings
  Index Cond: ((room_id = 1) AND (starts_at < '2026-02-01 18:00:00+00'))
  Filter: ((ends_at > '2026-02-01 09:00:00+00') AND (status = 'ACTIVE'))
  Execution Time: 0.153 ms
```

Мои брони (keyset по времени):

```
Limit
  -> Incremental Sort (Sort Key: starts_at DESC, id DESC)
       -> Index Scan using ix_bookings_user_start on bookings
            Index Cond: ((user_id = 7) AND (starts_at <= '2026-03-01 00:00:00+00'))
  Execution Time: 0.242 ms
```

## 5. Что не проверялось

- поведение под нагрузкой (50 RPS) — для этого нужен отдельный прогон;
- идемпотентность создания (ключ) — реализуется фильтром, в пилоте не включена;
- отправка события `booking.created` — нужен Kafka, в пилоте не поднималась.

Эти три пункта — не пробелы методички, а границы пилота.
