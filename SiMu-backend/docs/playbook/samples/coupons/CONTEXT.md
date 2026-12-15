# coupons-service

## Что делает
Хранит промокоды и учитывает их использование. Основные операции: применить купон,
посмотреть купон, создать купон, отключить купон.

## Как запустить
- сборка: `./gradlew -p docs/playbook/samples/coupons compileJava`
- тестов нет (компиляция + проверка схемы на PostgreSQL)
- порт: 8086 (пример), переменные: DB_URL, DB_USER, DB_PASSWORD

## Модель данных
| Сущность | Ключевые поля | Инварианты |
|---|---|---|
| Coupon | code (unique), discountPercent, maxUses, usedCount, validUntil, active | usedCount <= maxUses; скидка 1..100 |
| Redemption | couponId, userId, redeemedAt | один раз на (coupon, user) |

## API
| Метод | Путь | Что делает |
|---|---|---|
| POST | /api/v1/coupons/{code}/redeem | применить купон |
| GET | /api/v1/coupons/{code} | посмотреть купон |
| POST | /api/v1/coupons | создать (ADMIN) |
| PATCH | /api/v1/coupons/{code}/disable | отключить (ADMIN) |
| GET | /api/v1/coupons?cursor=&limit= | список с курсором |

## События
Не публикует и не читает.

## Где что лежит
| Что | Файл |
|---|---|
| сущности | src/main/java/org/example/coupons/entity |
| атомарный счётчик | repository/CouponRepository.incrementIfAvailable |
| логика применения | service/CouponService.redeem |
| коды ошибок | exception/ApiExceptionHandler |
| схема БД | docs/playbook/pilot2/schema.sql |

## Решения (кратко)
- лимит меняем условным UPDATE, а не read-modify-write (см. DECISIONS.md);
- сначала вставка Redemption (unique), потом инкремент лимита;
- 410 для просроченного/отключённого, 409 для исчерпанного и повторного.

## Известные долги
- нет интеграционных тестов;
- нет теста на вторую страницу.

## Что дальше
1. Тест на вторую страницу списка.
2. Тест на гонку через Testcontainers.
3. Метрика coupon_redeemed_total.