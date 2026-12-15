
---

# Блок Б. Настройка проекта

## Б1. Структура

```
service-name/
├── build.gradle
├── Dockerfile
└── src/main/java/org/example/<service>/
    ├── <Service>Application.java
    ├── config/          # Security, Cache, Kafka, OpenAPI, S3
    ├── controller/      # тонкий: валидация + вызов сервиса
    ├── service/         # бизнес-логика и транзакции
    ├── repository/      # только доступ к данным
    ├── entity/          # JPA-сущности
    ├── dto/             # record-ы запросов/ответов
    ├── mapper/          # MapStruct
    ├── client/          # вызовы других сервисов
    ├── security/        # фильтры, JWT
    ├── kafka/           # consumer/producer/outbox
    └── exception/       # доменные исключения
```

**Правило слоёв:** controller не знает про Entity, repository не знает про DTO,
service не знает про HTTP.

## Б2. Зависимости: что когда нужно

| Зависимость | Обязательно? | Когда да |
|---|---|---|
| `spring-boot-starter-web` | ✅ | сервис с HTTP |
| `spring-boot-starter-data-jpa` | ✅ | есть БД |
| `spring-boot-starter-validation` | ✅ | есть входные DTO |
| `spring-boot-starter-security` | ✅ | есть приватные эндпоинты |
| `spring-boot-starter-actuator` | ✅ | всегда |
| `micrometer-registry-prometheus` | ✅ | всегда |
| `liquibase-core` | ✅ | миграции (не `ddl-auto`) |
| `postgresql` | ✅ | прод-БД |
| `spring-boot-starter-data-redis` | 🔶 | есть кэш/rate limit/сессии |
| `spring-kafka` | 🔶 | есть события |
| `mapstruct` + `lombok-mapstruct-binding` | 🔶 | больше 3 маппингов |
| `springdoc-openapi-starter-webmvc-ui` | 🔶 | публичное API |
| `micrometer-tracing-bridge-otel` | 🔶 | есть трассировка |
| `spring-boot-testcontainers` + `testcontainers:postgresql` | ✅ | интеграционные тесты |

⛔ `spring-boot-starter-data-rest` и `ddl-auto: update` — не использовать.

## Б3. Конфигурация

`application.yml` (минимум для прода):

```yaml
server:
  port: ${SERVER_PORT:8080}
  shutdown: graceful
  tomcat:
    accept-count: 200
    max-connections: 10000

spring:
  application.name: ride-service
  threads.virtual.enabled: ${VIRTUAL_THREADS:true}
  lifecycle.timeout-per-shutdown-phase: 20s
  datasource:
    url: jdbc:postgresql://${DB_HOST}:${DB_PORT}/${DB_NAME}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: ${DB_POOL:20}   # 🔧 пример; считать от max_connections БД
      connection-timeout: 30000
  jpa:
    hibernate.ddl-auto: validate
    open-in-view: false
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.xml

management:
  endpoints.web.exposure.include: health,info,prometheus,metrics
  endpoint.health.probes.enabled: true
  metrics.distribution.percentiles-histogram.http.server.requests: true
```

**Про виртуальные потоки.** При `spring.threads.virtual.enabled=true` Tomcat выполняет запросы
на виртуальных потоках, и `threads.max` перестаёт быть ограничителем — его не нужно трогать.
Ограничивают другие вещи: `max-connections`, пул БД (Hikari), таймауты внешних вызовов и память.
Виртуальные потоки дают выигрыш только там, где время уходит на ожидание ввода-вывода,
а не на вычисления.

**Правила:**
- ни одного секрета в файле — только `${ENV}` без дефолта для паролей;
- дефолты допустимы только для локального профиля;
- `open-in-view: false` всегда (иначе соединение с БД живёт до сериализации JSON).

## Б4. Docker

```dockerfile
# syntax=docker/dockerfile:1
FROM gradle:8.14-jdk21 AS build
ARG MODULE_NAME=music-service
USER root
WORKDIR /app
ENV GRADLE_USER_HOME=/gradle-cache

# сначала только build-файлы: слой зависимостей кэшируется отдельно от кода
COPY settings.gradle build.gradle gradle.properties ./
COPY common/build.gradle ./common/
COPY ${MODULE_NAME}/build.gradle ./${MODULE_NAME}/

RUN --mount=type=cache,target=/gradle-cache,sharing=locked \
    gradle :${MODULE_NAME}:dependencies --no-daemon -q

COPY common ./common
COPY ${MODULE_NAME} ./${MODULE_NAME}

RUN --mount=type=cache,target=/gradle-cache,sharing=locked \
    gradle :${MODULE_NAME}:bootJar -x test --no-daemon

FROM eclipse-temurin:21-jre-alpine
ARG MODULE_NAME=music-service
RUN addgroup -S app && adduser -S -G app app
WORKDIR /app
COPY --from=build /app/${MODULE_NAME}/build/libs/*.jar app.jar
RUN chown -R app:app /app
USER app
ENTRYPOINT ["java", "-jar", "app.jar"]
```

**Почему так:** build-файлы копируются до исходников — слой зависимостей не пересобирается при
каждом изменении кода. Кэш Gradle монтируется через cache mount. Финальный образ — JRE без
инструментов сборки, процесс под непривилегированным пользователем. JVM в контейнере сама
учитывает лимит памяти; `-XX:MaxRAMPercentage=75` можно добавить, если нужен явный предел.

**Обязательно:** non-root пользователь, `MaxRAMPercentage` вместо `-Xmx`,
healthcheck на `/actuator/health/liveness`.

## Б5. Наблюдаемость (ставится до первого эндпоинта)

| Что | Как | Зачем |
|---|---|---|
| health | `/actuator/health/liveness`, `/readiness` | k8s-пробы |
| метрики | `/actuator/prometheus` | RPS, p95/p99, ошибки, пул |
| логи | JSON в stdout, `requestId` в MDC | разбор инцидента |
| трейсы | OTLP → Jaeger/Tempo | где именно тормозит |

**Минимальный набор метрик, на которые ставятся алерты:**

```promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))   # ошибки
histogram_quantile(0.99, sum by (le) (rate(http_server_requests_seconds_bucket[5m])))
hikaricp_connections_pending                                        # очередь за соединением
```

## Б6. Безопасность (каркас)

| Вопрос | Да → | Нет → |
|---|---|---|
| Есть внешние пользователи? | JWT (access 15–60 мин + refresh) | internal API key |
| Нужны роли? | `roles` в токене + `@PreAuthorize` | `isAuthenticated()` |
| Есть вызовы между сервисами? | `X-Internal-Token` + отдельный путь `/internal/**` | — |
| Есть публичные эндпоинты? | явный whitelist в SecurityConfig | `anyRequest().authenticated()` |
| Принимаете файлы? | лимит размера + проверка MIME | — |

⛔ Нельзя: `permitAll()` на `/actuator/**` в интернете; доверие `X-User-*` от клиента;
одинаковый секрет для JWT и internal-ключа.

## Б7. CI

Минимум (GitHub Actions): build + unit-тесты → integration-тесты (Testcontainers) →
сборка образов с тегом коммита → валидация манифестов. Деплой — отдельным шагом,
только после зелёных тестов.

✅ Чек-лист блока Б:
- [ ] проект собирается одной командой
- [ ] `ddl-auto: validate`, схема — только Liquibase
- [ ] есть health/readiness и метрики
- [ ] секреты только из окружения
- [ ] Docker-образ под non-root
- [ ] CI зелёный на пустом проекте
- [ ] логи содержат requestId