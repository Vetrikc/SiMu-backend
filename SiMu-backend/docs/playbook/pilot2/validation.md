# Проверка на живом PostgreSQL 16

Схема [schema.sql](schema.sql) применена к отдельной базе. Сценарии повторяют логику сервиса.

## 1. Лимит: два пользователя берут последнее использование

Логика приложения: вставить redemption, затем атомарно увеличить счётчик; если строк 0 — откат.

```sql
begin;
insert into redemptions (coupon_id, user_id) values (1, :user);
update coupons set used_count = used_count + 1
 where id = 1 and used_count < max_uses;
\if :ROW_COUNT
  commit;
\else
  rollback;
\endif
```

Результат:

```
session 1 (user 100): BEGIN INSERT 0 1 UPDATE 1 COMMIT
session 2 (user 200): BEGIN INSERT 0 1 UPDATE 0 ROLLBACK
итог: used=1, redemptions=1
```

Второй запрос увидел, что `used_count` уже равен `max_uses`, получил 0 строк и откатил
вставку. Лимит не превышен, «лишняя» запись не осталась.

## 2. Один раз на пользователя

```
insert into redemptions (coupon_id, user_id) values (1, 100);
ERROR: duplicate key value violates unique constraint "uq_redemption_coupon_user"
```

## 3. Лимит защищён и в БД

```
update coupons set used_count = 2 where id = 1;
ERROR: new row for relation "coupons" violates check constraint "ck_coupon_limit"
```

Даже если в коде появится ошибка, база не даст записать `used_count > max_uses`.

## 4. Скидка вне диапазона

```
insert into coupons (code, discount_percent, max_uses, valid_until)
values ('BAD', 150, 10, now() + interval '1 day');
ERROR: violates check constraint "coupons_discount_percent_check"
```

## 5. Что не проверялось

- поведение под конкурентной нагрузкой через HTTP (нужен запущенный сервис);
- истечение срока (проверяется в коде по `validUntil`);
- отсутствие пользователя в запросе (проверяется фильтром).
