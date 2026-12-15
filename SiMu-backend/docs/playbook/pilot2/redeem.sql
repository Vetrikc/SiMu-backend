\set ON_ERROR_STOP on
begin;
insert into redemptions (coupon_id, user_id) values (1, :user);
update coupons set used_count = used_count + 1 where id = 1 and used_count < max_uses;
\if :ROW_COUNT
  commit;
\else
  rollback;
\endif
