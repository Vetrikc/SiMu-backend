# А4–А6: карточки сервисов

Формат — из А10, сокращённо. Полный шаблон у каждого сервиса свой design.md.

---

## 1. identity-service

**Что делает:** регистрация, вход, роли, блокировка, выдача JWT.

| Сущность | Поля | Инварианты |
|---|---|---|
| User | id, email, passwordHash, roles, status | email уникален; пароль только хэш |

**Состояния:** ACTIVE → BLOCKED → DELETED.

**API:** POST /auth/signup, POST /auth/signin, GET /auth/me, POST /internal/users/{id}/block.

**События:** user.registered, user.blocked, user.deleted.

---

## 2. catalog-service

**Что делает:** товары, категории, цены, витрина.

| Сущность | Поля | Инварианты |
|---|---|---|
| Product (корень) | id, sellerId, name, price, status | цена > 0; продавец существует |
| Category | id, name, parentId | нет циклов |
| ProductStockView | productId, available | read model, обновляется событием |

**Состояния:** DRAFT → ACTIVE → ARCHIVED. Наличие — вычисляемое из read model.

**API:** GET /products?cursor, GET /products/{id}, POST /internal/products (seller).

**События:** product.updated, product.archived. Читает: stock.changed.

---

## 3. inventory-service

**Что делает:** остатки и резервы под заказ.

| Сущность | Поля | Инварианты |
|---|---|---|
| Stock | productId, available, reserved, version | available >= 0, reserved >= 0 |
| Reservation (корень) | id, orderId, status | один резерв на заказ |

**Состояния резерва:** ACTIVE → CONFIRMED / RELEASED / REJECTED.

**API:** GET /internal/stock?productIds, POST /internal/stock (seller).

**События:** stock.reserved, stock.rejected, stock.released, stock.changed.
Потребляет: order.created, order.cancelled, payment.refunded.

---

## 4. order-service

**Что делает:** заказы, позиции, статусы, оркестрация оформления.

| Сущность | Поля | Инварианты |
|---|---|---|
| Order (корень) | id, userId, status, totalAmount, reservationId, paymentId | итог = сумма позиций; один активный платёж |
| OrderItem | orderId, productId, qty, priceSnapshot | цена фиксируется при оформлении |

**Состояния:** PENDING → RESERVED → PAID → CONFIRMED; PENDING/RESERVED → CANCELLING → CANCELLED.

**API:** POST /orders (Idempotency-Key), GET /orders/{id}, GET /me/orders, POST /orders/{id}/cancel.

**События:** order.created, order.cancelled, order.confirmed.
Потребляет: stock.*, payment.*.

---

## 5. payment-service

**Что делает:** авторизация и списание, возвраты.

| Сущность | Поля | Инварианты |
|---|---|---|
| Payment (корень) | id, orderId, amount, status, providerRef | один платёж на заказ; возврат <= списано |

**Состояния:** PENDING → AUTHORIZED → CAPTURED; FAILED; REFUNDED.

**API:** POST /internal/payments (идемпотентно по orderId), GET /payments/{id}.

**События:** payment.authorized, payment.failed, payment.refunded.
Потребляет: order.created, order.cancelled.

---

## 6. notification-service

**Что делает:** шаблоны, подписки, отправка писем и пушей.

| Сущность | Поля | Инварианты |
|---|---|---|
| Template | id, code, locale, body | код+локаль уникальны |
| Subscription | userId, channel, enabled | один набор на пользователя |
| Delivery | id, userId, templateCode, status | повтор не отправляет дважды |

**Состояния:** QUEUED → SENT / FAILED.

**API:** внутренний, публичного нет.

**События:** notification.sent, notification.failed. Читает все бизнес-события.

---

## Что не вошло (и почему)

| Что | Почему |
|---|---|
| корзина как сервис | это черновик заказа, отдельная БД не нужна |
| поиск как сервис | read model внутри catalog, отдельный индекс |
| доставка | внешний провайдер, интеграция позже |
| аналитика | читает события, не участвует в транзакциях |
