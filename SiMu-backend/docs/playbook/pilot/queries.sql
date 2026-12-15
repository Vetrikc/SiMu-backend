-- Запросы, выписанные в блоке Г.

-- 1. Брони комнаты за период (пересечение интервалов)
explain analyze
select id, user_id, starts_at, ends_at, status
from bookings
where room_id = 1
  and status = 'ACTIVE'
  and starts_at < '2026-02-01 18:00+00'
  and ends_at   > '2026-02-01 09:00+00'
order by starts_at;

-- 2. Мои брони (keyset по starts_at, id)
explain analyze
select id, room_id, starts_at, ends_at, status
from bookings
where user_id = 7
  and (starts_at, id) < ('2026-03-01 00:00+00', 100)
order by starts_at desc, id desc
limit 20;

-- 3. Отмена своей брони
update bookings
set status = 'CANCELLED', cancelled_at = now(), updated_at = now()
where id = 42 and user_id = 7 and status = 'ACTIVE'
returning id;
