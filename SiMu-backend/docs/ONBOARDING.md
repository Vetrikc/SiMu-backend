# SiMu — онбординг-манифест

> Как пройти путь от кнопки в интерфейсе до записи в базе и обратно.
> Документ описывает **фактическую** реализацию, включая места, где фронтенд и бэкенд расходятся.

**Репозитории**

| Репозиторий | Что внутри |
|---|---|
| <code>SiMu-backend/</code> (вложенная папка) | Gradle-мультимодуль: common, api-gateway, auth-service, user-service, music-service, playlist-service, deploy, scripts, docs |
| <code>SiMu-frontend/</code> | Spring Boot 3.4.3 + Thymeleaf + Tailwind, серверный клиент на :8090 |

**Обозначения**

- «Фронт» — <code>SiMu-frontend/src/main/java/org/simu/client</code> и шаблоны <code>src/main/resources/templates</code>.
- «Бэк» — модули внутри <code>SiMu-backend/</code>.
- Пути к файлам даны от корня соответствующего репозитория.
- В конце каждого раздела — «Как проверить»: что нажать и что увидеть.

---

## 0. Быстрый старт (5 минут)

### 0.1. Поднять бэкенд

~~~bash
cd SiMu-backend
cp .env.example .env          # при необходимости поправьте порты и URL
docker compose up -d --build
docker compose ps
~~~

Проверка: <code>curl http://localhost:8081/actuator/health</code> должен вернуть 200 (это nginx → шлюз).

### 0.2. Поднять фронтенд

~~~bash
cd SiMu-frontend
./mvnw spring-boot:run        # или ./mvnw clean package && java -jar target/client-1.0.0.jar
~~~

Открыть <http://localhost:8090>. Фронтенд ходит в <code>BACKEND_URL</code> (по умолчанию <code>http://localhost:8081</code>).

### 0.3. Что где открывается

| Адрес | Что это |
|---|---|
| <http://localhost:8090> | интерфейс SiMu |
| <http://localhost:8081> | nginx-edge, точка входа в API |
| <http://localhost:8081/actuator/health> | health шлюза через nginx |
| <http://localhost:8082..8085> | auth, user, music, playlist напрямую (Swagger и отладка) |
| <http://localhost:8025> | MailHog: письма подтверждения и сброса пароля |
| <http://localhost:9001> | MinIO Console (логин из <code>.env</code>), аудиофайлы в бакете |
| <http://localhost:9090> | Prometheus |
| <http://localhost:3000> | Grafana (дашборд SiMu) |
| <http://localhost:16686> | Jaeger |

### 0.4. Что проверить в <code>.env</code> для локального UI

- <code>APP_PUBLIC_URL=http://localhost:8090</code> — иначе ссылки из писем (подтверждение e-mail, сброс пароля) будут вести на старый порт 5173.
- <code>OAUTH_FRONTEND_REDIRECT_URI=http://localhost:8090/oauth2/callback</code> — иначе Google-вход вернёт браузер на чужой адрес.
- <code>GOOGLE_CLIENT_ID</code> и <code>GOOGLE_CLIENT_SECRET</code> — если пусты, кнопка «Продолжить с Google» вернёт ошибку <code>OAUTH_NOT_CONFIGURED</code> (это штатное поведение).
- <code>JWT_SECRET</code> — общий для шлюза и всех сервисов; не короче 32 байт.

---

## 1. Как проходит запрос

### 1.1. Общая цепочка

~~~text
Браузер
  └─> фронтенд :8090 (Spring MVC, сессия, Thymeleaf)
        └─> BackendClient (RestClient)
              └─> nginx-edge :8081
                    ├─ /api/v1/music/**  ──> music-service (напрямую, минуя шлюз)
                    └─ всё остальное    ──> api-gateway :8081 (реплики)
                                              └─> auth / user / playlist / music
                                                    └─> PostgreSQL, Redis, MinIO, Kafka
~~~

Ключевой принцип: **браузер общается только с фронтендом**. Токены лежат в серверной HTTP-сессии и в браузер не попадают; в браузере только cookie сессии.

### 1.2. Маршрутизация nginx

Файл: <code>deploy/nginx/nginx.conf</code>.

| Путь | Куда идёт | Особенность |
|---|---|---|
| <code>/api/v1/music</code> и <code>/api/v1/music/**</code> | <code>music-service</code> и <code>music-service-2</code> | чтение каталога и загрузка идут напрямую; шлюз не участвует |
| <code>/</code> | <code>api-gateway</code>, <code>api-gateway-2</code>, <code>api-gateway-3</code> | <code>least_conn</code>, keepalive |

Важно: при прямом заходе в music-service нет заголовков <code>X-User-*</code>, поэтому <code>HeaderAuthenticationFilter</code> в music-service **сам проверяет Bearer JWT** тем же секретом (<code>jwt.secret</code>). Отзыв токена (чёрный список) при этом не проверяется — он живёт только на шлюзе. Учтите это при проектировании ограничений.

### 1.3. Маршруты шлюза

Файл: <code>api-gateway/src/main/java/org/example/simu/gateway/config/GatewayConfig.java</code>.

| Путь | Сервис |
|---|---|
| <code>/api/v1/auth/**</code> | auth-service |
| <code>/api/v1/users/**</code> | user-service |
| <code>/api/v1/playlists/**</code> и <code>/api/v1/me/**</code> | playlist-service |
| <code>/api/v1/music/**</code> | music-service (нужен для прямых вызовов и Swagger) |

На каждом маршруте шлюз сначала **удаляет** входящие <code>X-User-Id</code>, <code>X-User-Name</code>, <code>X-User-Roles</code>, <code>X-Internal-Token</code> (защита от подделки), затем запускает <code>AuthenticationFilter</code>, который после проверки JWT записывает доверенные значения обратно.

### 1.4. Фильтры шлюза

| Фильтр / класс | Что делает |
|---|---|
| <code>RateLimitFilter</code> | fixed-window лимит по IP и пути в Redis: signin 5/мин, signup 5/мин, recovery 3/мин, refresh/logout 30/мин, oauth 10/мин; при превышении 429 и код <code>RATE_LIMIT_EXCEEDED</code> |
| <code>RouterValidator</code> | список открытых путей: signin, signup, refresh, logout, forgot-password, reset-password, verify-email, oauth2/**, actuator |
| <code>AuthenticationFilter</code> | проверяет подпись и срок JWT, затем <code>TokenBlacklistService.isRevoked(...)</code>, кладёт <code>X-User-*</code> |
| <code>TokenBlacklistService</code> | одним MGET читает три ключа Redis (jti, блокировка пользователя, «выдан до»), положительный ответ «не отозван» кэширует в Caffeine на 1 с |
| <code>SecurityConfig</code>, <code>CorsConfig</code> | CORS для внешних клиентов (браузеру с серверным UI CORS не нужен) |

### 1.5. Аутентификация внутри сервисов

- В каждом сервисе есть <code>HeaderAuthenticationFilter</code>: он берёт идентичность из <code>X-User-*</code>, а если заголовков нет — проверяет Bearer JWT сам.
- <code>CurrentUserResolver</code> в playlist/user-service достаёт <code>userId</code> из заголовка/атрибута запроса. **Из тела запроса userId никогда не берётся** — иначе это был бы IDOR.
- <code>/api/v1/internal/**</code> защищён отдельным ключом <code>X-Internal-Token</code> (сравнение за постоянное время). Шлюз такие пути наружу не маршрутизирует, а входящий заголовок удаляет.

### 1.6. Сессия фронтенда и обновление токенов

Файлы: <code>session/SessionAuthStore.java</code>, <code>api/BackendClient.java</code>, <code>session/SessionAuth.java</code>.

- После входа/регистрации/Google фронтенд кладёт <code>accessToken</code>, <code>refreshToken</code>, имя пользователя и время истечения в <code>HttpSession</code>.
- Перед каждым вызовом <code>refreshIfExpiring()</code>: если до истечения access-токена меньше 30 секунд — <code>POST /api/v1/auth/refresh</code>, пара заменяется.
- Если бэкенд ответил 401, <code>BackendClient.call</code> делает <code>refresh()</code> и повторяет запрос **один раз**. Если обновить не удалось — сессия очищается.
- Выйти из сессии можно только через <code>POST /logout</code> (CSRF-защиты в приложении нет, но метод меняет состояние — учитывайте это).

### 1.7. Ошибки

- Сервисы возвращают <code>{ "message": "...", "errorCode": "..." }</code>.
- Фронтенд в <code>Messages.java</code> переводит <code>errorCode</code> в человекочитаемую строку из <code>messages_ru.properties</code> / <code>messages_en.properties</code>; если код неизвестен, показывается сообщение бэкенда или общий текст.
- <code>GlobalControllerAdvice</code>: ошибка при GET → страница <code>error-page</code>; при POST → flash-ошибка и редирект назад.

---

## 2. Карта фич

| Фича | Где на фронте | Основной код бэкенда | Раздел |
|---|---|---|---|
| Регистрация | лендинг → «Создать аккаунт», форма <code>/signup</code> | SecurityController, UserService, AccountService, TokenService, PlaylistClient | [3.1](#f-registration) |
| Подтверждение e-mail | ссылка из письма → <code>/verify-email</code> | AccountController, AccountService | [3.2](#f-verify) |
| Вход по паролю | форма <code>/signin</code> | SecurityController, AuthenticationManager, TokenService | [3.3](#f-signin) |
| Выход | кнопка в сайдбаре → <code>POST /logout</code> | TokenController, TokenService (blacklist) | [3.4](#f-logout) |
| Автопродление токенов | невидимо, <code>BackendClient</code> | TokenController <code>/refresh</code> | [3.5](#f-refresh) |
| Восстановление пароля | <code>/forgot-password</code>, <code>/reset-password</code> | AccountController, AccountService, EmailService | [3.6](#f-recovery) |
| Вход через Google | кнопка «Продолжить с Google» | OAuth2Controller, Pkce, ExternalLoginService, LoginTicketStore | [3.7](#f-oauth) |
| Библиотека/каталог | <code>/home</code> | MusicController, MusicService (keyset + кэш) | [3.8](#f-library) |
| Поиск | поле на <code>/home</code> (JS-фильтр) | MusicController <code>/search</code> (UI не вызывает) | [3.9](#f-search) |
| Загрузка трека | <code>/upload</code> | MusicController, S3Service, MusicService | [3.10](#f-upload) |
| Страница трека / удаление | <code>/music/{id}</code>, формы delete | MusicController, MusicService (soft delete) | [3.11](#f-track) |
| Плеер | кнопки ▶ на карточках, <code>app.js</code> | — (чистый JS) | [3.12](#f-player) |
| Плейлисты | <code>/playlists</code>, <code>/playlists/{id}</code> | PlaylistService, MyPlaylistsController, PlaylistController, MusicServiceClient | [3.13](#f-playlists) |
| Профиль | <code>/profile</code> | Auth <code>/me</code>, UserController, UserProfileService | [3.14](#f-profile) |
| Удаление аккаунта | кнопка в профиле | UserController, Auth internal, события UserDeleted | [3.15](#f-delete-account) |
| Локализация RU/EN | переключатель в шапке | — (фронтенд: MessageSource + messages_*.properties) | [3.16](#f-i18n) |
| Только на бэкенде | — | роли, идемпотентность, аудит, outbox, кэши, метрики | [4](#backend-only) |

---

## 3. Фичи по шагам

Формат каждого раздела: **сценарий → цепочка вызовов → где смотреть → нюансы → как проверить**.

<a id="f-registration"></a>
### 3.1. Регистрация

**Сценарий.** На лендинге нажать «Создать аккаунт» → форма <code>/signup</code> → заполнить username, e-mail, пароль → «Зарегистрироваться» → попасть в <code>/home</code> уже авторизованным.

**Цепочка**

1. <code>templates/index.html</code> — ссылка «Создать аккаунт» ведёт на <code>/signup</code>; форма в <code>templates/auth/signup.html</code> делает <code>POST /signup</code> с полями username/email/password. HTML-атрибуты задают ограничения: username 2–20 символов, пароль от 6 с заглавной буквой и цифрой.
2. <code>web/AuthController.java → signup(...)</code> — принимает форму, вызывает <code>authApi.signup(username, email, password)</code>.
3. <code>api/AuthApi.java → signup</code> → <code>BackendClient.postPublic("/api/v1/auth/signup", SignupRequest)</code> — запрос без токена.
4. nginx (<code>location /</code>) → <code>api-gateway</code>. <code>RateLimitFilter</code>: лимит 5 регистраций в минуту с IP. <code>RouterValidator</code> считает путь открытым, проверки JWT нет.
5. <code>auth-service: SecurityController.signup(...)</code>:
   - проверяет занятость username и e-mail → при конфликте 400 <code>USER_ALREADY_EXISTS</code>;
   - <code>passwordEncoder.encode</code> (BCrypt) и <code>UserService.createUser(...)</code> — сохраняет пользователя и **в той же транзакции** пишет событие <code>UserRegistered</code> через <code>OutboxWriter</code> (<code>Propagation.MANDATORY</code>, таблица <code>outbox_events</code>);
   - <code>AccountService.requestEmailVerification(user)</code> — создаёт одноразовый токен (в БД только SHA-256-хэш, TTL 24 часа) и отправляет письмо через <code>EmailService</code> (в локальном стеке — MailHog);
   - <code>PlaylistClient.createDefaultPlaylist(userId)</code> — внутренний вызов <code>POST /api/v1/internal/users/{userId}/default-playlist</code> с ключом <code>X-Internal-Token</code>; playlist-service создаёт плейлист «Favorites». Вызов **нефатальный**: недоступность playlist-service не ломает регистрацию (ошибка только в лог);
   - <code>TokenService.issue(user, ip, userAgent)</code> — access JWT (1 час) + refresh-токен (30 дней, в базе хэш, привязан к family id);
   - <code>LoginAuditService.record(...)</code> — запись в <code>login_audit</code>;
   - ответ 201: <code>token</code>, <code>refreshToken</code>, <code>expiresIn</code>, <code>refreshExpiresIn</code>, <code>userId</code>.
6. Фронт: <code>AuthController.store(...)</code> кладёт пару токенов в сессию, flash «Аккаунт создан…», редирект на <code>/home</code>.
7. Асинхронно: <code>OutboxPublisher</code> (планировщик раз в секунду) забирает неопубликованные строки, отправляет в Kafka-топик <code>simu.user.events</code> (ключ — <code>userId</code>, заголовок <code>eventType=UserRegistered</code>), помечает published. <code>user-service: UserEventsConsumer</code> создаёт строку профиля (проекция). Если событие не дошло, профиль создастся лениво при первом <code>GET /api/v1/users</code> — <code>UserProfileService</code> сходит в auth-service по внутреннему API и сохранит проекцию.

**Где смотреть**

| Шаг | Файл |
|---|---|
| Форма | <code>templates/auth/signup.html</code> |
| Контроллер фронта | <code>web/AuthController.java</code> |
| Клиент API | <code>api/AuthApi.java</code>, <code>api/BackendClient.java</code> |
| Контроллер регистрации | <code>auth-service/.../controller/SecurityController.java</code> |
| Пользователь + outbox | <code>auth-service/.../service/UserService.java</code>, <code>OutboxWriter.java</code> |
| Письмо и токен | <code>auth-service/.../service/AccountService.java</code>, <code>EmailService.java</code> |
| Токены | <code>auth-service/.../service/TokenService.java</code> |
| События | <code>auth-service/.../service/OutboxWriter.java</code>, <code>kafka/OutboxPublisher.java</code>, <code>user-service/.../kafka/UserEventsConsumer.java</code> |

**Нюансы**

- Подтверждение e-mail на регистрации **не обязательно**: сервер сразу выдаёт токены, а вход по паролю не проверяет <code>emailVerified</code>. Флаг влияет на отображение в профиле и на вход через Google (там <code>EmailNotVerifiedException</code>). Это осознанная (пока) упрощённая схема — не считайте письмо обязательным шагом.
- Создание «Favorites» синхронное и может не успеть, если playlist-service лежит; тогда при первом заходе в <code>/playlists</code> пользователь увидит пустой список — плейлист не появится задним числом.
- Пароль хэшируется BCrypt; в логах и ответах пароль не появляется.

**Как проверить**

1. UI: регистрация → вы в <code>/home</code>, в сайдбаре имя, в <code>/playlists</code> виден «Favorites», в MailHog письмо «Welcome to SiMu!».
2. API:

~~~bash
curl -i -X POST http://localhost:8081/api/v1/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","email":"alice@example.com","password":"Password1"}'
~~~

Ожидается 201 и JSON с token/refreshToken. Повторный тот же запрос — 400 <code>USER_ALREADY_EXISTS</code>. Пятый-шестой запрос подряд с одного IP — 429 <code>RATE_LIMIT_EXCEEDED</code>.
3. БД: <code>auth-db</code>, таблица <code>users</code> и <code>outbox_events</code>; через пару секунд событие уехало и появилось в <code>user-db</code> (проекция).

<a id="f-verify"></a>
### 3.2. Подтверждение e-mail

**Сценарий.** Пользователь открывает письмо в MailHog, переходит по ссылке «Confirm your e-mail address» → фронт <code>GET /verify-email?token=...</code> → backend помечает e-mail подтверждённым.

**Цепочка**

1. <code>EmailService.sendVerification</code> собирает ссылку <code>APP_PUBLIC_URL + "/verify-email?token=" + token</code>. В локальной среде <code>APP_PUBLIC_URL</code> должен быть <code>http://localhost:8090</code>.
2. <code>web/AuthController.verifyEmail(token)</code> → <code>AuthApi.verifyEmail</code> → <code>POST /api/v1/auth/verify-email</code> (публичный путь).
3. <code>auth-service: AccountController.verifyEmail</code> → <code>AccountService.verifyEmail</code>: ищет токен по SHA-256-хэшу, проверяет тип <code>VERIFY_EMAIL</code>, срок и признак использования, помечает использованным, ставит <code>emailVerified = true</code>, сбрасывает кэш каталога пользователей.
4. Ответ → фронт: flash «E-mail подтверждён» и редирект в <code>/profile</code> (если залогинен) или <code>/signin</code>.

**Как проверить.** MailHog → ссылка → в профиле у e-mail статус «подтверждён» (зелёный). Повторный переход по той же ссылке даст ошибку «ссылка недействительна или устарела». Без <code>APP_PUBLIC_URL=http://localhost:8090</code> ссылка уведёт на порт 5173.

<a id="f-signin"></a>
### 3.3. Вход по паролю

**Сценарий.** Форма <code>/signin</code> → username/password → «Войти» → сессия → <code>/home</code>.

**Цепочка**

1. <code>templates/auth/signin.html</code> → <code>POST /signin</code> → <code>AuthController.signin</code> → <code>AuthApi.signin</code> → <code>POST /api/v1/auth/signin</code> (публичный).
2. Шлюз: лимит 5 попыток в минуту с IP.
3. <code>SecurityController.signin</code>: <code>AuthenticationManager.authenticate(...)</code> поднимает пользователя через <code>UserDetailsService</code> (<code>UserService.loadUserByUsername</code>) и сверяет BCrypt. При ошибке — 401 <code>INVALID_CREDENTIALS</code> и запись в аудит с <code>success=false</code>.
4. Успех: <code>TokenService.issue</code>, запись аудита <code>success=true</code>, ответ с парой токенов.
5. Фронт кладёт токены в сессию, flash «С возвращением, …», редирект на <code>/home</code>.

**Нюансы.** Удалённый аккаунт не находится (мягкое удаление исключает его из запросов). Неподтверждённый e-mail вход не блокирует. Лимит на вход — по IP, поэтому за одним NAT все пользователи делят 5 попыток в минуту.

**Как проверить**

~~~bash
curl -i -X POST http://localhost:8081/api/v1/auth/signin \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"Password1"}'
~~~

200 с токенами; с неверным паролем — 401 <code>INVALID_CREDENTIALS</code>. В <code>auth-db</code> таблица <code>login_audit</code> получает обе записи.

<a id="f-logout"></a>
### 3.4. Выход

**Сценарий.** Кнопка «Выйти» в сайдбаре → <code>POST /logout</code> → редирект на лендинг.

**Цепочка**

1. <code>fragments/layout.html</code> (sidebar) — форма <code>POST /logout</code>.
2. <code>AuthController.logout</code> → <code>AuthApi.logout(refreshToken)</code> → <code>POST /api/v1/auth/logout</code> (публичный, лимит 30/мин).
3. <code>TokenController.logout</code> → <code>TokenService.logout</code>: отзывает предъявленный refresh-токен и кладёт <code>jti</code> access-токена в Redis-чёрный список с TTL до его истечения (<code>auth:revoked:{jti}</code>).
4. Шлюз на каждом защищённом запросе видит jti в списке и отвечает 401.
5. Фронт очищает сессию **в любом случае** (даже если бэкенд недоступен) и показывает flash.

**Нюанс.** Прямые запросы в music-service (через nginx) обходят шлюз и не проверяют чёрный список — после выхода старый access-токен ещё может читать каталог до истечения часа. Это следствие «быстрого» маршрута каталога.

<a id="f-refresh"></a>
### 3.5. Автопродление токенов (незаметная фича)

**Сценарий.** Пользователь долго сидит в интерфейсе; через час access-токен истекает, но страницы продолжают работать.

**Цепочка**

1. Перед любым вызовом бэкенда <code>BackendClient.call</code> вызывает <code>SessionAuthStore.refreshIfExpiring()</code>. Если до истечения меньше 30 секунд — <code>POST /api/v1/auth/refresh</code> напрямую через RestClient.
2. Если запрос всё же получил 401, <code>BackendClient.call</code> вызывает <code>refresh()</code> и повторяет запрос один раз.
3. <code>TokenController.refresh</code> → <code>TokenService.rotate</code>: находит refresh по хэшу; если токен уже отозван — **отзывает всё семейство** и отвечает 401 <code>INVALID_REFRESH_TOKEN</code> (сигнал кражи/гонки); если истёк — 401; иначе помечает старый использованным, выпускает новый в том же семействе и возвращает новую пару.
4. Фронт сохраняет новую пару. При неудаче — очищает сессию.

**Что видит пользователь при сбое.** Текущий запрос падает: GET → страница ошибки, POST → возврат на прежнюю страницу с ошибкой. Следующий заход на защищённую страницу уводит на <code>/signin</code>.

**Как проверить.** Подождать истечения (или уменьшить <code>JWT_ACCESS_EXPIRATION_MS</code> в <code>.env</code>), обновить страницу — в <code>auth-db</code> появится новая строка в <code>refresh_tokens</code>, старая помечена revoked. Повторить старый refresh через curl — 401 и отзыв семейства.

<a id="f-recovery"></a>
### 3.6. Восстановление пароля

**Сценарий.** «Забыли пароль?» → e-mail → письмо → ссылка → форма нового пароля → вход с новым паролем.

**Цепочка**

1. <code>/forgot-password</code> → <code>AuthApi.forgotPassword</code> → <code>POST /api/v1/auth/forgot-password</code> (публичный, лимит 3/мин).
2. <code>AccountService.requestPasswordReset</code>: если адрес не найден — **всё равно успех** (нельзя раскрывать, зарегистрирован ли e-mail); если найден — токен <code>RESET_PASSWORD</code> (TTL 30 минут) и письмо.
3. Ссылка <code>APP_PUBLIC_URL + /reset-password?token=...</code> → фронт показывает форму; токен уходит скрытым полем.
4. <code>POST /api/v1/auth/reset-password</code> → <code>AccountService.resetPassword</code>: проверяет и гасит токен, меняет BCrypt-хэш, вызывает <code>TokenService.revokeAllForUser</code> — все refresh-сессии отозваны.
5. Фронт очищает сессию и отправляет на <code>/signin</code> с сообщением.

**Нюанс.** Ответ на запрос сброса не зависит от существования адреса; письма при этом может не быть. Истёкший/использованный токен даёт <code>INVALID_TOKEN</code>.

**Как проверить.** MailHog → ссылка → новый пароль → старый пароль больше не работает, старые refresh-токены отозваны.

<a id="f-oauth"></a>
### 3.7. Вход через Google

**Сценарий.** Кнопка «Продолжить с Google» → Google consent → возврат → вы в <code>/home</code>.

**Цепочка**

1. Фронт <code>OAuthController</code>: <code>GET /oauth2/google</code> делает 302 на <code>BACKEND_URL + /api/v1/auth/oauth2/google</code> (браузер идёт в шлюз напрямую).
2. <code>auth-service: OAuth2Controller.start</code> генерирует <code>state</code>, <code>nonce</code>, PKCE <code>verifier</code>; сохраняет <code>OAuthFlow</code> в Redis (ключ — <code>flowId</code>), ставит HttpOnly cookie <code>oauth_flow</code> и редиректит на Google с <code>code_challenge=S256(verifier)</code>.
3. Google редиректит на <code>GET /api/v1/auth/oauth2/google/callback?code&state</code>. Сервис: берёт flow по cookie и **сразу удаляет** его (одноразовость), сверяет state за постоянное время, проверяет TTL 10 минут, меняет <code>code</code> + <code>verifier</code> на id_token у Google, проверяет подпись и <code>nonce</code>.
4. <code>ExternalLoginService.findOrCreate</code> связывает <code>(provider, subject)</code> с локальным пользователем; для нового пользователя создаётся запись без пароля с <code>emailVerified=true</code> и событием <code>UserRegistered</code> в outbox. Если Google не подтвердил e-mail — <code>OAUTH_EMAIL_NOT_VERIFIED</code>.
5. Вместо пары токенов сервис выдаёт **одноразовый ticket** в Redis и редиректит браузер на <code>OAUTH_FRONTEND_REDIRECT_URI?ticket=...</code> (по умолчанию в коде — <code>http://localhost:5173/oauth/callback</code>, поэтому для текущего фронта задайте <code>http://localhost:8090/oauth2/callback</code>).
6. Фронт <code>/oauth2/callback</code> → <code>AuthApi.exchangeTicket</code> → <code>POST /api/v1/auth/oauth2/exchange</code> (публичный, лимит 10/мин) → <code>OAuth2Controller.exchange</code> гасит ticket и выпускает пару токенов.
7. Фронт сохраняет сессию, запрашивает <code>/api/v1/auth/me</code> за username и уходит на <code>/home</code>.

**Нюансы.** Если <code>GOOGLE_CLIENT_ID/SECRET</code> не заданы — <code>OAUTH_NOT_CONFIGURED</code>. Токены Google в браузер не попадают. Одна и та же Google-почта, уже занятая обычным аккаунтом: связывание идёт по e-mail/идентичности в <code>ExternalLoginService</code> — смотрите этот класс, если меняете правила.

**Как проверить.** Нужны реальные Google-креды и <code>GOOGLE_REDIRECT_URI=http://localhost:8081/api/v1/auth/oauth2/google/callback</code> в консоли Google. Без них кнопка вернёт <code>OAUTH_NOT_CONFIGURED</code> — это нормально.

<a id="f-library"></a>
### 3.8. Библиотека (каталог) на /home

**Сценарий.** После входа открывается <code>/home</code>: список треков, поиск, кнопка загрузки, сайдбар с плейлистами.

**Цепочка**

1. <code>HomeController.library</code>: если сессии нет — редирект на <code>/signin</code>. Затем два вызова:
   - <code>musicApi.list()</code> → <code>GET /api/v1/music?limit=100</code>. Этот запрос nginx отправляет **напрямую** в music-service, минуя шлюз. Заголовков <code>X-User-*</code> нет, поэтому <code>HeaderAuthenticationFilter</code> music-service сам проверяет Bearer JWT (подпись, срок, роли) и создаёт контекст безопасности;
   - <code>userApi.myPlaylists()</code> → <code>GET /api/v1/me/playlists</code> → nginx → шлюз → playlist-service; шлюз проверяет JWT и передаёт <code>X-User-Id</code>, по нему сервис выбирает плейлисты.
2. <code>MusicController.getAllMusic(cursor, limit)</code> → <code>MusicService.getPage</code>. Ключ кэша <code>cursor:limit</code>, TTL 30 секунд; выборка keyset (<code>findPage</code>), <code>Slice</code> превращается в <code>PageResponse(items, nextCursor, hasMore)</code>.
3. Фронт <code>MusicApi.list()</code> берёт только <code>items</code> (одна страница до 100 треков), <code>UserApi.myPlaylists()</code> — список плейлистов; модель уходит в <code>templates/home.html</code>.

**Нюансы**

- Каталог **общий**: у трека нет владельца (поля <code>userId</code> нет), любой USER видит и может удалить любой трек. «Библиотека» в UI — это весь каталог, а не личная подборка.
- Фронт не использует пагинацию: <code>limit=100</code> и всё. Keyset-курсор доступен только API-клиентам.
- Карточки треков содержат <code>data-src</code> (публичный URL из MinIO), <code>data-search</code> (name + artist), кнопку play и форму удаления.

<a id="f-search"></a>
### 3.9. Поиск

**Сценарий.** Ввести строку в поле «Поиск…» — карточки на странице фильтруются без перезагрузки.

**Цепочка**

1. <code>templates/home.html</code>: <code>input#search</code>; карточки имеют <code>data-search="name artist"</code>; блок <code>#no-results</code>.
2. <code>static/js/app.js</code>: на <code>input</code> считает совпадения по <code>dataset.search</code> и скрывает/показывает карточки. Сетевого запроса нет.

**Фича, которой нет на фронте.** Бэкенд умеет искать на сервере: <code>GET /api/v1/music/search?q=...&amp;cursor=...&amp;limit=...</code> (минимум 2 символа, иначе 400; <code>MusicService.search</code> кэшируется, запрос keyset). На фронте метод <code>MusicApi.search</code> объявлен, но нигде не вызывается. Итог: UI ищет только среди 100 загруженных карточек, а серверный поиск по всей таблице доступен лишь через API.

**Как проверить**

~~~bash
TOKEN=...   # access-токен из ответа signin
curl -s -H "Authorization: Bearer $TOKEN" "http://localhost:8081/api/v1/music/search?q=mid&limit=5"
~~~

(search тоже идёт через nginx напрямую в music-service).

<a id="f-upload"></a>
### 3.10. Загрузка трека

**Сценарий.** «Загрузить трек» → форма <code>/upload</code> (название, исполнитель, файл) → после загрузки открывается страница трека.

**Цепочка**

1. <code>templates/upload.html</code> → <code>POST /upload</code> (multipart). Фронт ограничивает файл 20 МБ (<code>spring.servlet.multipart.max-file-size</code>).
2. <code>HomeController.upload</code>: проверяет сессию и что файл не пустой; <code>MusicApi.upload</code> собирает multipart из двух частей: <code>file</code> и JSON-часть <code>music</code> (<code>{name, artist}</code>, DTO <code>MusicUploadDTO</code>), и шлёт <code>POST /api/v1/music</code>.
3. nginx отправляет запрос в music-service (маршрут «напрямую»), JWT проверяется в самом сервисе.
4. <code>MusicController.uploadMusic(@RequestPart file, @RequestPart music)</code>:
   - проверяет пустой файл/имя, берёт расширение из имени файла;
   - ключ в S3: <code>name_artist_UUID.расширение</code>;
   - пишет файл во временный файл, <code>S3Service.uploadFile</code> кладёт объект в бакет и возвращает публичный URL (<code>S3_PUBLIC_URL/бакет/ключ</code>);
   - <code>MusicService.saveMusic</code> сохраняет метаданные и сбрасывает кэши каталога и поиска (все записи);
   - ответ 201 + <code>Location: /api/v1/music/{id}</code>; временный файл удаляется в <code>finally</code>.
5. Фронт: flash «Трек … загружен», редирект на <code>/music/{id}</code>.
6. Ошибки: пустой файл/ошибка S3/IO → 400 <code>FILE_PROCESSING_ERROR</code>.

**Нюансы и ограничения**

- Загрузка идёт мимо шлюза, поэтому лимиты частоты шлюза на неё не распространяются.
- В <code>deploy/nginx/nginx.conf</code> **не задан** <code>client_max_body_size</code>: по умолчанию nginx пропускает тело до 1 МБ. Трек больше 1 МБ через nginx получит 413, хотя фронт и Spring допускают 20 МБ. Для локальной проверки используйте файл < 1 МБ либо добавьте <code>client_max_body_size 20m;</code> в <code>server</code>.
- Проверяется только непустота файла и наличие расширения; содержимое (что это аудио) не валидируется.
- Владельца у трека нет; удалить его может любой USER.
- Аудио отдаётся по публичному URL бакета (без подписи) — ссылка доступна без токена.

**Как проверить.** Загрузить маленький файл → объект в MinIO Console, запись в <code>music-db</code>, трек в <code>/home</code> и на странице трека.

<a id="f-track"></a>
### 3.11. Страница трека и удаление

**Сценарий.** «Подробнее» на карточке → <code>/music/{id}</code>: проигрыватель, кнопка удаления, добавление в плейлист.

**Цепочка**

1. <code>HomeController.track(id)</code>: <code>GET /api/v1/music/{id}</code> (напрямую в music-service) + <code>GET /api/v1/music?limit=100</code> + <code>GET /api/v1/me/playlists</code> (через шлюз).
2. Удаление: форма <code>POST /music/{id}/delete</code> → <code>HomeController.delete</code> → <code>MusicApi.delete</code> → <code>DELETE /api/v1/music/{id}</code> → <code>MusicController.deleteMusic</code> → <code>MusicService.deleteMusic</code>: мягкое удаление (<code>markDeleted</code>, поле <code>deleted_at</code>), сброс кэшей каталога/поиска. S3-объект и ссылки плейлистов не трогаются.
3. Ответ 204 → фронт flash «Трек удалён» → редирект на <code>/home</code>.

**Нюансы.** <code>@SQLRestriction("deleted_at is null")</code> скрывает удалённый трек из всех запросов. В плейлистах остаются его id; при отображении фронт отбрасывает неизвестные (см. 3.13). Вернуть трек можно только вручную в БД. Владелец не проверяется — доступ на удаление у любого USER.

<a id="f-player"></a>
### 3.12. Плеер в браузере

**Сценарий.** Кнопка ▶ на карточке/странице трека — звук играет, внизу появляется название и исполнитель.

**Цепочка**

1. Внизу всех страниц — фрагмент <code>fragments/layout.html :: player</code>: тег <code>&lt;audio id="player"&gt;</code> и подписи.
2. <code>static/js/app.js</code>: клик по <code>.play-btn</code> берёт <code>data-src</code> (публичный URL объекта), ставит в <code>player.src</code>, вызывает <code>play()</code>, обновляет <code>#player-title</code> и <code>#player-subtitle</code>.

**Нюансы.** Бэкенд в воспроизведении не участвует; CORS для audio не нужен. Если удалить объект из MinIO или остановить MinIO — плеер перестанет играть, страница ошибки не появится. Публичный URL = <code>S3_PUBLIC_URL/бакет/ключ</code> (для compose — <code>http://localhost:9000</code>, доступ с машины пользователя).

<a id="f-playlists"></a>
### 3.13. Плейлисты

**Сценарий.** Сайдбар «Плейлисты» → список; создать новый; открыть; добавить/удалить трек; удалить плейлист.

**Список**

- <code>GET /playlists</code> → <code>UserApi.myPlaylists()</code> → <code>GET /api/v1/me/playlists</code> (шлюз → playlist-service). <code>MyPlaylistsController.getMyPlaylists</code> берёт <code>userId</code> из заголовка шлюза, <code>PlaylistService.getPlaylistsForUser</code> читает связи <code>user_playlists</code> и плейлисты; результат кэшируется (<code>playlist:library</code>, TTL 30 с).
- Для отображения «N треков» фронт дополнительно грузит <code>GET /api/v1/music?limit=100</code>.

**Создание**

1. Форма на <code>/playlists</code> → <code>POST /playlists</code> → <code>UserApi.createMyPlaylist(name)</code> → <code>POST /api/v1/me/playlists</code> <code>{name, description}</code>.
2. <code>MyPlaylistsController.createMyPlaylist</code> → <code>PlaylistService.createPlaylistForUser</code>: сохраняет плейлист и связь <code>user_playlists</code> в одной транзакции, сбрасывает кэш библиотеки, отвечает 201.
3. Фронт редиректит на <code>/playlists/{id}</code>.

**Просмотр**

- <code>GET /playlists/{id}</code> → <code>PlaylistApi.get(id)</code> → <code>GET /api/v1/playlists/{id}</code>.
- <code>PlaylistController.getPlaylist</code> вызывает <code>PlaylistService.getPlaylist(id, userId)</code>. <code>requireOwned</code> проверяет, что есть живая связь <code>user_playlists</code>; если нет — **404 PLAYLIST_NOT_FOUND** (не 403: чужой id не должен раскрывать существование).
- Фронт берёт список id треков из ответа и сопоставляет с полной библиотекой (<code>musicApi.list()</code>); незнакомые id (удалённые треки) отфильтровываются.

**Добавление трека**

- Два входа: со страницы плейлиста (<code>POST /playlists/{id}/tracks</code>) и со страницы трека (<code>POST /playlists/add-track</code>). Оба вызывают <code>PlaylistApi.addTrack(playlistId, musicId)</code> → <code>POST /api/v1/playlists/{playlistId}/tracks/{musicId}</code>.
- <code>PlaylistController.addTrack</code> → <code>PlaylistService.addTrackToPlaylist</code>: проверка владения → поиск плейлиста → <code>MusicServiceClient.getMusic(musicId)</code> (внутренний HTTP <code>GET /api/v1/internal/music/{id}</code> с <code>X-Internal-Token</code>) → если трек уже в плейлисте, возвращается текущее состояние без изменений → иначе <code>addTrack</code> и сохранение; кэш библиотеки сбрасывается.
- Если музыка не найдена: <code>MUSIC_NOT_FOUND</code> (404).

**Удаление плейлиста**

- <code>POST /playlists/{id}/delete</code> → <code>PlaylistApi.delete</code> → <code>DELETE /api/v1/playlists/{id}</code> → <code>PlaylistService.deletePlaylist</code>: мягко удаляет плейлист и все связи <code>user_playlists</code>, сбрасывает кэш.

**Нюансы**

- Событий в Kafka playlist-service **не публикует** (только потребляет <code>UserDeleted</code> от auth). Поэтому «плейлист создан» во внешний мир не сообщается.
- <code>Idempotency-Key</code> сервис поддерживает (<code>IdempotencyFilter</code>), но фронтенд этот заголовок не отправляет — защита от двойного создания работает только для API-клиентов.
- Кэш библиотеки TTL 30 секунд + инвалидация по всем изменениям.

<a id="f-profile"></a>
### 3.14. Профиль

**Сценарий.** «Профиль» → ФИО/username, e-mail, роли, статус подтверждения, дата регистрации, кнопка удаления.

**Цепочка**

1. <code>ProfileController.profile</code> (требует сессию) вызывает:
   - <code>authApi.me()</code> → <code>GET /api/v1/auth/me</code> (через шлюз, защищён) — <code>AccountController.me</code>: username, email, roles, <code>emailVerified</code>, <code>passwordLoginEnabled</code>, <code>createdAt</code>;
   - <code>userApi.info()</code> → <code>GET /api/v1/users</code> (через шлюз, user-service) — <code>UserController.getUserInfo</code> → <code>UserProfileService.getProfile(username)</code>: читает проекцию из своей таблицы, а при её отсутствии — фолбэк во внутренний auth API и сохранение проекции (самовосстановление). Ответ сейчас содержит только <code>username</code>.
2. Шаблон <code>profile.html</code> показывает данные из <code>MeResponse</code> (не из user-service).
3. Удаление аккаунта — отдельная кнопка, см. 3.15.

**Нюансы.** Если Kafka-событие о регистрации ещё не обработано, user-service всё равно ответит за счёт фолбэка. user-service здесь — пример read-проекции; полезные поля профиля (роли, подтверждение) живут в auth-service, поэтому профиль строится по <code>/me</code>.

<a id="f-delete-account"></a>
### 3.15. Удаление аккаунта

**Сценарий.** Кнопка «Удалить аккаунт» → подтверждение (JS <code>confirm</code>) → аккаунт исчезает, сессия очищается, редирект на лендинг.

**Цепочка**

1. Форма <code>POST /profile/delete</code> → <code>ProfileController.deleteAccount</code> → <code>UserApi.deleteAccount()</code> → <code>DELETE /api/v1/users/me</code> (через шлюз).
2. <code>user-service: UserController.deleteAccount</code>: берёт <code>userId</code> из заголовка/атрибутов, вызывает <code>AuthServiceClient.deleteUser(userId)</code> → внутренний <code>DELETE /api/v1/internal/users/{id}</code> в auth-service.
3. <code>auth-service: InternalUserController</code> → <code>UserService.deleteUser</code>: мягкое удаление пользователя, запись <code>UserDeleted</code> в outbox, сброс кэша пользователей, <code>TokenService.blockUserTokens(userId)</code> (ключ в Redis, запрещающий токены пользователя).
4. user-service затем мягко удаляет свою проекцию профиля и сбрасывает кэш.
5. Фронт очищает сессию и показывает flash.
6. Асинхронно: <code>OutboxPublisher</code> → <code>simu.user.events</code> → <code>playlist-service: UserEventsConsumer</code> (только <code>UserDeleted</code>) → <code>PlaylistService.softDeleteUserLibrary</code>: мягко удаляет плейлисты и связи пользователя; <code>user-service: UserEventsConsumer</code> применяет событие к проекции (идемпотентно).

**Нюансы.** Токены пользователя перестают приниматься шлюзом сразу (блокировка), а вот прямые запросы в music-service (мимо шлюза) проверяют только подпись и срок — до истечения access-токена удалённый пользователь ещё может читать каталог. Обработчики Kafka ловят исключения и логируют их; при сбое у playlist-service остатки библиотеки придётся дочистить. S3-файлы не удаляются.

<a id="f-i18n"></a>
### 3.16. Локализация RU/EN

**Где.** <code>config/AppConfig.java</code> (MessageSource, SessionLocaleResolver, LocaleChangeInterceptor), <code>resources/messages_ru.properties</code>, <code>messages_en.properties</code>, <code>templates/fragments/layout.html</code> (переключатель), <code>api/Messages.java</code> (перевод кодов ошибок).

**Цепочка**

1. В шапке/сайдбаре/на страницах входа — ссылки <code>?lang=ru</code> и <code>?lang=en</code>. <code>LocaleChangeInterceptor</code> читает параметр <code>lang</code> и сохраняет локаль в сессии (<code>SessionLocaleResolver</code>), по умолчанию — <code>ru</code>.
2. Шаблоны используют <code>th:text="#{...}"</code>, <code>th:placeholder</code>, <code>th:title</code>; все подписи, кнопки, заголовки страниц берутся из бандлов. <code>html th:lang</code> меняется вместе с локалью.
3. Коды ошибок бэкенда (<code>INVALID_CREDENTIALS</code>, <code>RATE_LIMIT_EXCEEDED</code> и т. д.) переводятся в <code>Messages.humanize</code> по ключу <code>error.&lt;КОД&gt;</code> из тех же бандлов; локаль берётся из текущего запроса.

**Что локализовано не полностью.** Flash-сообщения в контроллерах фронтенда (<code>AuthController</code>, <code>HomeController</code>, <code>PlaylistController</code>, <code>ProfileController</code>, <code>OAuthController</code>) остались зашитыми по-русски. При английском интерфейсе после действий вы увидите русские уведомления. Это известный долг; шаблоны и ошибки API — переведены.

**Как проверить.** Переключить язык в шапке → подписи меняются; вызвать ошибку (неверный пароль) → сообщение на выбранном языке; выполнить действие с flash-уведомлением → оно останется русским.

<a id="backend-only"></a>
## 4. Фичи, которых нет на фронте (бэкенд целиком)

Здесь собрано то, что реализовано в сервисах, но не имеет кнопки в интерфейсе. Это хорошие точки для демонстрации API и для доработки UI.

### 4.1. Роли и внутренние API

- Публичных эндпоинтов управления ролями нет. Роли меняет только внутренний API:
  <code>PATCH /api/v1/internal/users/{id}/roles</code> с телом <code>{"roles":["USER","ADMIN"]}</code> и заголовком <code>X-Internal-Token</code> на порт auth-service (8082) напрямую.
- <code>UserService.updateRoles</code>: нормализует роли, пишет <code>RoleChanged</code> в outbox, сбрасывает кэш, отзывает все refresh-токены и выставляет «токены, выданные до» — старые access-токены перестают приниматься шлюзом.
- Остальные внутренние эндпоинты:

| Эндпоинт | Сервис | Кто вызывает |
|---|---|---|
| <code>GET /api/v1/internal/users/{username}</code> | auth | user-service (фолбэк профиля) |
| <code>PATCH /api/v1/internal/users/{id}/roles</code> | auth | вручную/будущий админ-сервис |
| <code>DELETE /api/v1/internal/users/{id}</code> | auth | user-service при удалении аккаунта |
| <code>POST /api/v1/internal/users/{userId}/default-playlist</code> | playlist | auth при регистрации |
| <code>GET /api/v1/internal/music/{id}</code> | music | playlist при добавлении трека |

Пример проверки (значение ключа — <code>INTERNAL_API_KEY</code> из <code>.env</code>, порт сервиса — 8082):

~~~bash
curl -X PATCH http://localhost:8082/api/v1/internal/users/1/roles \
  -H "X-Internal-Token: <ключ>" -H "Content-Type: application/json" \
  -d '{"roles":["USER","ADMIN"]}'
~~~

Без заголовка будет 401. Шлюз эти пути не маршрутизирует.

### 4.2. Аудит входов

Таблица <code>login_audit</code> (auth-service) пополняется при регистрации, входе, неудачном входе, OAuth-входе. <code>LoginAuditService.record(...)</code> пишет пользователя/username, флаг успеха, причину, IP, User-Agent, провайдера. Просмотр — SQL-запросом (UI нет).

### 4.3. Ограничение частоты

<code>RateLimitFilter</code> на шлюзе: ключ <code>rl:{path}:{ip}:{минута}</code> в Redis, окно фиксированное, <code>INCR</code> + <code>EXPIRE</code> на 2 минуты. Лимиты: signin/signup — 5/мин, recovery (forgot/reset/verify) — 3/мин, refresh/logout — 30/мин, oauth — 10/мин. Значения переопределяются переменными <code>RATE_LIMIT_*</code> в <code>.env</code>. Лимита на каталог нет.

### 4.4. Идемпотентность

<code>playlist-service: IdempotencyFilter</code> обрабатывает <code>POST</code> с заголовком <code>Idempotency-Key</code>: первый успешный ответ сохраняется в таблицу <code>idempotency_keys</code> (ключ — заголовок), повтор возвращает сохранённый статус/тело и заголовок <code>Idempotent-Replay: true</code>. <code>IdempotencyCleanup</code> по расписанию чистит старые ключи. Фронтенд ключ не передаёт — проверять через curl:

~~~bash
curl -i -X POST http://localhost:8081/api/v1/me/playlists \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -H "Idempotency-Key: test-123" -d '{"name":"Demo"}'
~~~

Повторите с тем же ключом — второй плейлист не создастся. Ключи привязаны к пользователю и маршруту.

### 4.5. События: outbox, Kafka, DLT

- Публикует события **только auth-service**: <code>UserRegistered</code>, <code>UserDeleted</code>, <code>RoleChanged</code> в топик <code>simu.user.events</code> (6 партиций, ключ — <code>userId</code>, тип — в заголовке <code>eventType</code>).
- <code>OutboxWriter</code> пишет событие в ту же транзакцию (<code>MANDATORY</code>), поэтому база и событие согласованы. <code>OutboxPublisher</code> раз в секунду забирает неопубликованные строки и отправляет; метрика <code>outbox.unpublished</code> показывает отставание.
- Потребители: <code>user-service</code> (проекция профиля: регистрация, удаление, смена ролей) и <code>playlist-service</code> (только <code>UserDeleted</code> — чистит библиотеку). Обработчики идемпотентны и ловят ошибки, чтобы «ядовитое» сообщение не остановило консьюмер.
- Для ошибок объявлен DLT-топик <code>simu.user.events.DLT</code> и <code>DeadLetterPublishingRecoverer</code> в конфигурации потребителей (см. <code>KafkaErrorConfig</code>).
- Музыка и плейлисты событий не публикуют — в системе только пользовательские события.

Наглядно: создайте пользователя и посмотрите <code>outbox_events</code>, затем <code>user-db</code> (проекция) и <code>playlist-db</code> (Favorites). Kafka можно смотреть через UI/CLI, если поднят.

### 4.6. Кэши

| Ключ/кэш | Где | TTL | Инвалидация |
|---|---|---|---|
| <code>music:page</code>, <code>music:search</code> | music-service | 30 с | сброс всех записей при upload/delete |
| <code>playlist:library</code> | playlist-service | 30 с | сброс при создании/добавлении/удалении/очистке библиотеки |
| <code>user:profiles</code> | user-service | 10 мин | по username при удалении/смене данных |
| <code>notRevokedCache</code> (Caffeine) | шлюз | 1 с | только положительный результат; отозванные не кэшируются |

### 4.7. Наблюдаемость и документация API

- Actuator на каждом сервисе: <code>/actuator/health</code>, <code>/actuator/health/liveness</code>, <code>/actuator/health/readiness</code>, <code>/actuator/prometheus</code>.
- Prometheus (9090) собирает метрики, Grafana (3000) — дашборд <code>simu-overview</code> (provisioning в <code>deploy/monitoring/grafana</code>), Jaeger (16686) — трассировки по OTLP (<code>deploy/monitoring/tracing.env</code>).
- Swagger/OpenAPI (springdoc) доступен на портах самих сервисов (например, <code>http://localhost:8082/swagger-ui.html</code>); через шлюз он не проксируется. Это удобно для ручных вызовов внутренних API.

---

## 5. Docker: локальный стенд

Файл: <code>docker-compose.yml</code> (корень <code>SiMu-backend</code>). Compose-проект называется <code>simu</code>.

### 5.1. Что поднимается

| Группа | Сервисы |
|---|---|
| Инфраструктура | <code>auth-db</code>, <code>user-db</code>, <code>music-db</code>, <code>playlist-db</code> (PostgreSQL 16), <code>redis</code>, <code>kafka</code> (KRaft), <code>minio</code> + <code>minio-init</code>, <code>mailhog</code> |
| Приложение | <code>api-gateway</code> + <code>api-gateway-2</code> + <code>api-gateway-3</code>, <code>auth-service</code>, <code>user-service</code>, <code>music-service</code> + <code>music-service-2</code>, <code>playlist-service</code>, <code>edge</code> (nginx) |
| Наблюдаемость | <code>prometheus</code>, <code>grafana</code>, <code>jaeger</code> |

Порты по умолчанию:

| Что | Порт |
|---|---|
| API через nginx-edge | 8081 |
| auth / user / music / playlist напрямую | 8082 / 8083 / 8084 / 8085 |
| PostgreSQL | 5434 (auth), 5435 (user), 5436 (music), 5437 (playlist) |
| Redis / Kafka (внутри) / Kafka (снаружи) | 6379 / 9092 / 9094 |
| MinIO API / Console | 9000 / 9001 |
| MailHog UI / SMTP | 8025 / 1025 |
| Prometheus / Grafana / Jaeger UI | 9090 / 3000 / 16686 |

### 5.2. Как устроены образы

Dockerfile у каждого модуля (например, <code>music-service/Dockerfile</code>): многоступенчатая сборка <code>gradle:8.14-jdk21</code> → <code>eclipse-temurin:21-jre-alpine</code>, копирование build-файлов раньше исходников (кэш слоёв), cache-mount для Gradle, запуск от непривилегированного пользователя, <code>-XX:MaxRAMPercentage=75</code>. Аргумент <code>MODULE_NAME</code> выбирает модуль. Compose собирает образы локально (<code>build.context: .</code>).

### 5.3. Зависимости и проверки

- У инфраструктуры healthcheck'и; приложение стартует только после <code>condition: service_healthy</code>.
- <code>minio-init</code> создаёт бакеты и политику доступа.
- <code>edge</code> монтирует <code>deploy/nginx/nginx.conf</code>.
- Все сервисы получают настройки из переменных окружения; секреты — из <code>.env</code> (он в <code>.gitignore</code>).

### 5.4. Команды

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs -f music-service
docker compose restart auth-service
docker compose down          # данные в томах сохраняются
docker compose down -v       # ВНИМАНИЕ: удаляет тома с БД и файлами
docker compose up -d --build music-service music-service-2
~~~

Пересобрать после изменения кода: <code>docker compose up -d --build <сервис></code>. После правки <code>.env</code> — <code>docker compose up -d</code>.

### 5.5. Проверка стенда

~~~bash
curl -i http://localhost:8081/actuator/health
curl -i -X POST http://localhost:8081/api/v1/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"username":"demo","email":"demo@example.com","password":"Password1"}'
~~~

Письмо — в MailHog, файлы — в MinIO Console, дашборды — в Grafana/Jaeger.

---

## 6. Kubernetes

### 6.1. Состав

<code>deploy/k8s</code>:

| Путь | Что |
|---|---|
| <code>base/namespace.yaml</code> | namespace <code>simu</code> |
| <code>base/configmap.yaml</code> | адреса сервисов, параметры |
| <code>base/secret.example.yaml</code> / <code>secret.yaml</code> | секреты (в <code>secret.yaml</code> лежат dev-значения; не кладите туда боевые) |
| <code>base/deployments.yaml</code> | 5 развёртываний, пробы, ресурсы |
| <code>base/services.yaml</code> | сервисы |
| <code>base/ingress.yaml</code> | ingress для фронтенда/API |
| <code>base/migrations.yaml</code> | Job миграций Liquibase |
| <code>base/hpa.yaml</code>, <code>pdb.yaml</code>, <code>networkpolicy.yaml</code> | автомасштабирование, бюджеты прерывания, сетевые политики |
| <code>base/podmonitor.yaml</code> | сбор метрик Prometheus Operator |
| <code>overlays/kind/</code> | локальный kind: stateful-зависимости, патчи ingress, отключение HPA/сетевых политик |

Stateful-компоненты (PostgreSQL, Redis, Kafka, MinIO, MailHog) в <code>base</code> намеренно не описаны — в реальном кластере это managed-сервисы или операторы. Для kind они поднимаются в <code>overlays/kind/stateful-dev.yaml</code>.

### 6.2. Как ставить

**kind (проверка манифестов):**

~~~bash
bash scripts/k8s/up.sh
kubectl -n simu get pods
curl -H "Host: simu.local" http://localhost:8081/actuator/health
~~~

Скрипт создаёт кластер, собирает образы, загружает их в kind, генерирует секреты из <code>.env</code>, применяет overlay. Нужны 6+ ядер, 10+ ГБ памяти, kind и kubectl. В kind HPA отключены (нет metrics-server) и NetworkPolicy не применяются.

**Обычный кластер (k3s / managed):**

~~~bash
kubectl apply -f deploy/k8s/base/namespace.yaml
bash scripts/k8s/secret.sh        # генерирует secret.yaml из .env
kubectl apply -f deploy/k8s/base/secret.yaml
kubectl apply -f deploy/k8s/base/migrations.yaml
kubectl wait --for=condition=complete job -l role=migration -n simu --timeout=300s
kubectl apply -k deploy/k8s/base
~~~

Миграции выполняются отдельным Job до раскатки приложений, чтобы две реплики не меняли схему одновременно.

### 6.3. Проверки и эксплуатация

- Пробы: readiness/liveness на <code>/actuator/health/readiness</code> и <code>/actuator/health/liveness</code>.
- <code>kubectl -n simu get pods,svc,ingress,hpa,pdb</code>, <code>kubectl -n simu describe pod ...</code>, <code>kubectl -n simu logs deploy/music-service</code>.
- Образы в манифестах обновляются тегом коммита в CI (см. раздел 7).
- Подробности и разбор типовых ошибок kind — в <code>deploy/k8s/README.md</code> (ImagePullBackOff у MinIO, Kafka CrashLoop из-за порта 9093, ingress на неправильном узле и т. п.).
- Мониторинг кластера: <code>deploy/monitoring/kube-prometheus-stack.sh</code> + <code>kube-prometheus-values.yaml</code>; дашборд Grafana провижинится из <code>deploy/monitoring/grafana</code>.

---

## 7. CI/CD

Файл: <code>.github/workflows/ci.yml</code>. Триггеры: <code>push</code> в <code>main</code>, <code>develop</code>, <code>feature-microservices</code>; <code>pull_request</code>.

| Job | Что делает | Когда |
|---|---|---|
| <code>build</code> | <code>./gradlew build</code> (юнит-тесты), компиляция примеров из <code>docs/playbook/samples</code>, выгрузка отчётов тестов | всегда |
| <code>integration</code> | <code>./gradlew integrationTest</code> (Testcontainers) + отчёты | после build |
| <code>images</code> | matrix по 5 модулям: Buildx-сборка и пуш в GHCR <code>ghcr.io/&lt;owner&gt;/simu-&lt;module&gt;:&lt;sha&gt;</code>, кэш GHA | после build; push только при push-событии |
| <code>manifests</code> | kustomize: подставляет тег коммита в образы и проверяет рендер <code>base</code> и <code>overlays/kind</code> | после build |

**Что здесь есть и чего нет.** Автоматической доставки в кластер нет: пайплайн собирает, тестирует, публикует образы и валидирует манифесты, а раскатка делается вручную (<code>scripts/k8s/up.sh</code> или <code>kubectl apply -k ...</code>). Секреты в CI — только <code>GITHUB_TOKEN</code> для GHCR.

**Повторить локально:**

~~~bash
cd SiMu-backend
./gradlew build --no-daemon
./gradlew integrationTest --no-daemon
docker build -f music-service/Dockerfile --build-arg MODULE_NAME=music-service -t simu-music:local .
cd deploy/k8s/base && kustomize build . > /dev/null
~~~

**Известное ограничение.** Ветка <code>feature-microservices</code> в GitHub защищена правилом (GH013), поэтому push из этого окружения отклоняется; изменения доставляются через новую ветку/PR. Это не связано с кодом.

---

## 8. Известные особенности и грабли (сводка)

| Что | Детали | Что делать |
|---|---|---|
| У музыки нет владельца | Каталог общий; любой USER может удалить любой трек | Добавить <code>owner_id</code> и проверку владельца, если нужны личные библиотеки |
| Обход шлюза для каталога | nginx ведёт <code>/api/v1/music/**</code> прямо в music-service; шлюз не проверяет чёрный список, лимиты не действуют | Помните об этом; для строгого отзыва токенов переводите каталог через шлюз или проверяйте blacklist в music-service |
| Лимит размера загрузки | В nginx нет <code>client_max_body_size</code> → тела больше 1 МБ получают 413 | Добавить <code>client_max_body_size 20m;</code> в <code>server</code> |
| Email не подтверждается при входе | <code>emailVerified</code> не блокирует парольный вход (только Google) | Если подтверждение обязательно — добавить проверку в провайдер/контроллер входа |
| Idempotency-Key | Бэкенд поддерживает, фронт не отправляет | Добавить заголовок в <code>BackendClient</code> для POST-созданий |
| Поиск и пагинация | UI: клиентский фильтр и лимит 100; API: серверный поиск и keyset | Перевести UI на <code>/api/v1/music/search</code> и курсоры |
| OAuth-редирект | Дефолт в коде — <code>http://localhost:5173/oauth/callback</code> | Прописать <code>APP_PUBLIC_URL</code> и <code>OAUTH_FRONTEND_REDIRECT_URI</code> под порт 8090 |
| Flash-сообщения | В контроллерах фронта зашиты по-русски | Вынести в те же <code>messages_*.properties</code> |
| S3-объекты | Soft delete не удаляет файл; ссылки публичные | Продумать retention/подписи URL |
| Удаление аккаунта | Очистка плейлистов через Kafka асинхронна и best-effort | Смотреть логи <code>playlist-service</code> при расхождениях |
| <code>secret.yaml</code> в git | Содержит dev-значения | Не коммитить боевые секреты; использовать <code>secret.example.yaml</code> |
| README фронтенда | Таблица маршрутов устарела (<code>/api/v1/users/playlists</code> вместо <code>/api/v1/me/playlists</code>) | Доверять коду и этому документу |

---

## 9. Если что-то не идёт

| Симптом | Где смотреть | Причина/решение |
|---|---|---|
| 502 от фронтенда | <code>docker compose ps</code>, логи <code>api-gateway</code>/<code>edge</code> | сервис не поднялся; зависимости не healthy |
| Постоянный редирект на <code>/signin</code> | сессия | refresh не удался (истёк/отозван) — войдите заново; проверьте <code>JWT_ACCESS_EXPIRATION_MS</code> |
| 429 на входе | Redis + <code>RateLimitFilter</code> | превышен лимит 5/мин с IP; подождите минуту или поменяйте <code>RATE_LIMIT_*</code> |
| Письмо не пришло | MailHog, логи <code>auth-service</code> | неверный <code>APP_PUBLIC_URL</code> или SMTP; проверьте контейнер <code>mailhog</code> |
| Ссылка из письма ведёт на 5173 | <code>.env</code> | задайте <code>APP_PUBLIC_URL=http://localhost:8090</code> |
| Google: <code>OAUTH_NOT_CONFIGURED</code> | <code>.env</code> | не заданы <code>GOOGLE_CLIENT_ID/SECRET</code> |
| 413 при загрузке | nginx | см. раздел 8 (лимит 1 МБ) |
| Трек есть в каталоге, но не играет | MinIO, URL | объект не загружен/бакет недоступен; URL строится от <code>S3_PUBLIC_URL</code> |
| Профиль в user-service пуст/устарел | <code>user-db</code>, Kafka | проекция отстала; сработает фолбэк в auth-service; проверьте outbox/Kafka |
| Нет событий в Kafka | <code>auth-db.outbox_events</code> | публикатор не работает или Kafka недоступна; смотрите метрику <code>outbox.unpublished</code> |
| Кириллица в логике/консоли Windows | кодировка консоли | это только отображение; файлы в UTF-8 |

---

## 10. Что читать дальше

- <code>docs/playbook/index.html</code> (или <code>PLAYBOOK.md</code>) — полный плейбук разработки сервиса и чек-листы.
- <code>docs/architecture.md</code> — архитектурные решения и схема.
- <code>docs/highload-roadmap.md</code> — план масштабирования и узкие места.
- <code>docs/load-testing.md</code> и <code>scripts/bench/README.md</code> — методика нагрузочных испытаний и цифры.
- <code>deploy/k8s/README.md</code> — практика развёртывания в kind и кластере.
- <code>SiMu-frontend/README.md</code> — запуск клиента (таблицу маршрутов сверяйте с кодом).
- <code>docs/Пояснительная_записка_SiMu.docx</code> — описание проекта для защиты.

---

**Короткий маршрут для нового разработчика:** поднять compose и фронт → пройти регистрацию → посмотреть письмо в MailHog → загрузить трек → создать плейлист → выйти и войти снова → открыть раздел 3 нужной фичи и пройти по файлам из таблицы «Где смотреть». Если поведение расходится с этим документом — верьте коду и обновите документ.
