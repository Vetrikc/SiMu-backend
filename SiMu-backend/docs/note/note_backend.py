# -*- coding: utf-8 -*-
import note_style as s


def backend(doc):
    s.h1(doc, "8. Инженерные решения бэкенда")
    s.p(doc, "В этом разделе собраны решения, которые отличают проект от типового учебного "
              "приложения: они касаются безопасности, согласованности данных и производительности. "
              "Для каждого приведены задача, идея решения и фрагмент кода.")

    s.h2(doc, "8.1. Отзыв access-токенов без лишних обращений к Redis")
    s.p(doc, "Задача: после выхода из системы access-токен должен перестать работать, но проверять "
              "чёрный список в Redis на каждом запросе дорого — это три сетевых обращения на запрос "
              "и заметная доля процессорного времени шлюза.")
    s.p(doc, "Решение: три ключа (отозванный jti, заблокированный пользователь, признаки "
              "недействительности токенов, выданных до момента) читаются одним запросом MGET. "
              "Положительный ответ «не отозван» кэшируется в Caffeine на одну секунду, поэтому "
              "повторные запросы того же пользователя не доходят до Redis. Кэшируется только "
              "отрицательный результат: отозванный токен никогда не считается валидным.")
    s.code(doc, """
public Mono<Boolean> isRevoked(String jti, Long userId, Long issuedAt) {
    String cacheKey = jti + "|" + userId + "|" + issuedAt;
    if (Boolean.TRUE.equals(notRevokedCache.getIfPresent(cacheKey))) {
        return Mono.just(false);
    }
    List<String> keys = List.of("auth:revoked:" + jti,
                                "auth:user-blocked:" + userId,
                                "auth:user-invalid-before:" + userId);
    return redis.opsForValue().multiGet(keys)
            .map(values -> revoked(values, issuedAt))
            .doOnNext(revoked -> { if (!revoked) notRevokedCache.put(cacheKey, true); });
}
""")
    s.p(doc, "Эффект: один сетевой переход вместо трёх, а в пределах секунды — ноль обращений к "
              "Redis. Отзыв применяется с задержкой не более секунды, что является осознанным "
              "компромиссом между безопасностью и пропускной способностью.")

    s.h2(doc, "8.2. Ротация refresh-токенов и обнаружение повторного использования")
    s.p(doc, "Задача: украденный refresh-токен не должен давать злоумышленнику бессрочный доступ. "
              "Решение: токены объединяются в семейство, при обновлении старый помечается "
              "использованным, а новый выдаётся в том же семействе. Если старый токен предъявлен "
              "повторно, всё семейство отзывается: либо легитимный клиент потерял сеть, либо токен "
              "украден.")
    s.code(doc, """
@Transactional(noRollbackFor = InvalidRefreshTokenException.class)
public TokenPair rotate(String rawRefreshToken, String ip, String userAgent) {
    RefreshToken current = repository.findByTokenHash(hash(rawRefreshToken))
            .orElseThrow(() -> new InvalidRefreshTokenException("unknown token"));
    if (current.getRevokedAt() != null) {
        repository.revokeFamily(current.getFamilyId(), Instant.now());
        throw new InvalidRefreshTokenException("token reuse detected");
    }
    if (current.getExpiresAt().isBefore(Instant.now())) {
        throw new InvalidRefreshTokenException("expired");
    }
    current.setRevokedAt(Instant.now());
    RefreshToken next = repository.save(
            buildRefreshToken(current.getUserId(), current.getFamilyId(), newRawToken()));
    current.setReplacedBy(next.getId());
    return new TokenPair(jwtCore.generateAccessToken(...), next.getRaw(), ...);
}
""")
    s.p(doc, "В базе хранится только SHA-256-хэш токена, поэтому утечка дампа не даёт возможности "
              "войти. Аннотация noRollbackFor намеренная: запись об отзыве семейства должна "
              "сохраниться, несмотря на выброшенное исключение.")

    s.h2(doc, "8.3. Вход через Google по PKCE")
    s.p(doc, "Задача: разрешить вход через внешний провайдер, не храня секреты и не принимая "
              "токены, предназначенные для других приложений. Решение: поток Authorization Code "
              "с PKCE. Клиент создаёт случайный верификатор, сервер хранит его хэш в Redis вместе с "
              "состоянием потока, а на callback проверяет совпадение и обменивает код на токен.")
    s.numbered(doc, [
        "приложение формирует code_verifier, code_challenge = S256(verifier) и state;",
        "браузер уходит на страницу Google с challenge и state;",
        "Google возвращает code и state, сервер сверяет state за постоянное время;",
        "сервер обменивает code и verifier на id_token, проверяет подпись и nonce;",
        "пользователь связывается с внешней идентичностью по паре (provider, subject).",
    ])
    s.p(doc, "Проверка подписи id_token выполняется библиотекой Google, а сопоставление "
              "nonce защищает от подмены ответа. Одноразовый билет входа хранится в Redis и "
              "живёт несколько минут, после чего заменяется обычной парой JWT.")

    s.h2(doc, "8.4. Транзакционный outbox и SKIP LOCKED")
    s.p(doc, "Задача: сервис меняет данные в своей базе и должен сообщить об этом другим, но "
              "запись в базу и отправка в Kafka — две разные системы, и между ними возможен сбой. "
              "Решение: событие сохраняется в таблицу outbox в той же транзакции, что и изменение. "
              "Отдельный публикатор забирает пачку строк запросом FOR UPDATE SKIP LOCKED, переводит "
              "их в состояние SENDING, отправляет и помечает результат.")
    s.p(doc, "Ключевая деталь: отправка выполняется вне транзакции. Сначала короткая транзакция "
              "захватывает строки и меняет статус, затем идёт сетевой вызов, затем отдельная "
              "транзакция фиксирует результат. Так блокировки не удерживаются на время ожидания "
              "брокера, а несколько экземпляров публикатора не мешают друг другу.")
    s.code(doc, """
@Scheduled(fixedDelayString = "${outbox.interval-ms:1000}")
public void publish() {
    List<OutboxEvent> batch = claim();
    for (OutboxEvent e : batch) {
        try {
            kafka.send(topic, e.getAggregateId().toString(), e.getPayload())
                 .get(10, TimeUnit.SECONDS);
            markSent(e.getId());
        } catch (Exception ex) {
            markFailed(e.getId(), ex);
        }
    }
}

@Transactional
List<OutboxEvent> claim() {
    List<OutboxEvent> batch = repository.lockPending(100);
    batch.forEach(e -> e.setStatus(Status.SENDING));
    return batch;
}
""")
    s.p(doc, "Дополнительно публикуется метрика outbox.unpublished — количество неотправленных "
              "событий, по которой строится алерт. Лимит попыток переводит «ядовитое» событие в "
              "парковку, чтобы оно не блокировало очередь.")

    s.h2(doc, "8.5. Идемпотентные потребители и DLT")
    s.p(doc, "Kafka гарантирует доставку «хотя бы один раз», поэтому обработчик обязан выдерживать "
              "повторы. Каждое событие содержит eventId; потребитель в той же транзакции, что и "
              "бизнес-изменение, вставляет eventId в таблицу processed_events. Конфликт первичного "
              "ключа означает, что событие уже обработано.")
    s.table(doc, ["Механизм", "Что защищает"], [
        ["processed_events(event_id)", "повторная доставка одного события"],
        ["UNIQUE(бизнес-ключ)", "повторный эффект даже без таблицы событий"],
        ["DeadLetterPublishingRecoverer", "«ядовитые» сообщения после N попыток"],
        ["Ключ партиции = id агрегата", "порядок событий одного объекта"],
    ], widths=[7.0, 9.0])
    s.p(doc, "Конфигурация слушателя: ручное подтверждение offset, три потока-потребителя и "
              "повтор с фиксированной задержкой. После исчерпания попыток сообщение уходит в "
              "топик .DLT, а offset фиксируется, чтобы обработка не остановилась.")

    s.h2(doc, "8.6. Ключ идемпотентности HTTP")
    s.p(doc, "Задача: мобильная сеть теряет ответ, клиент повторяет запрос и создаёт второй "
              "плейлист. Решение: заголовок Idempotency-Key и таблица ключей с первичным ключом "
              "(user_id, key). Запись создаётся до выполнения операции, а успешный ответ "
              "сохраняется и возвращается при повторе с заголовком Idempotent-Replay.")
    s.code(doc, """
@Component
public class IdempotencyFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response,
                                    FilterChain chain) throws IOException, ServletException {
        String key = request.getHeader("Idempotency-Key");
        if (!"POST".equals(request.getMethod()) || key == null || key.isBlank()) {
            chain.doFilter(request, response);
            return;
        }
        Long userId = (Long) request.getAttribute("simu.userId");
        var stored = repository.findByUserIdAndKey(userId, key);
        if (stored.isPresent()) {
            response.setStatus(stored.get().getResponseStatus());
            response.setHeader("Idempotent-Replay", "true");
            response.getWriter().write(stored.get().getResponseBody());
            return;
        }
        ContentCachingResponseWrapper wrapper = new ContentCachingResponseWrapper(response);
        chain.doFilter(request, wrapper);
        int status = wrapper.getStatus();
        if (status >= 200 && status < 300) {
            repository.save(new IdempotencyKey(key, userId, status, body(wrapper)));
        }
        wrapper.copyBodyToResponse();
    }
}
""")

    s.h2(doc, "8.7. Keyset-пагинация и кэш страниц")
    s.p(doc, "Задача: каталог листается быстро и без дублей при вставках, а клиент не должен "
              "получать весь список. Решение: курсор — идентификатор последнего элемента; запрос "
              "выбирает limit + 1, чтобы понять, есть ли продолжение, без отдельного count. "
              "Готовая страница кэшируется в Redis на 30 секунд.")
    s.code(doc, """
@Cacheable(cacheNames = "music:page", key = "#cursor + ':' + #limit")
@Transactional(readOnly = true)
public PageResponse<MusicDTO> getPage(Long cursor, int limit) {
    Slice<Music> slice = repository.findPage(cursor, PageRequest.of(0, limit + 1));
    boolean hasMore = slice.hasNext();
    List<Music> page = hasMore ? slice.getContent().subList(0, limit) : slice.getContent();
    Long next = hasMore ? page.get(page.size() - 1).getId() : null;
    return new PageResponse<>(page.stream().map(mapper::toDto).toList(), next, hasMore);
}
""")
    s.p(doc, "Значения кэша сериализуются в JDK-формате, потому что записи с дженериками "
              "теряют тип при JSON-сериализации и превращаются в словари. Это был реальный "
              "инцидент: под нагрузкой кэш возвращал список словарей вместо DTO.")

    s.h2(doc, "8.8. Ограничение частоты запросов")
    s.p(doc, "Задача: не дать подобрать пароль или завалить аутентификацию. Решение: фильтр на "
              "шлюзе с ключом rl:{path}:{ip}:{minute} и счётчиком INCR. Для критичных путей "
              "(вход, регистрация, восстановление) лимиты ниже, для остальных — общий.")
    s.code(doc, """
private Mono<Void> check(ServerWebExchange exchange, int limit) {
    String key = "rl:" + exchange.getRequest().getPath() + ":"
            + clientIp(exchange) + ":"
            + Instant.now().getEpochSecond() / 60;
    return redis.opsForValue().increment(key)
            .flatMap(count -> {
                if (count == 1) {
                    return redis.expire(key, Duration.ofSeconds(61)).thenReturn(count);
                }
                return Mono.just(count);
            })
            .flatMap(count -> count > limit
                    ? tooManyRequests(exchange)
                    : chain.filter(exchange));
}
""")
    s.p(doc, "Известное ограничение: два вызова (INCR и EXPIRE) не атомарны, а окно привязано к "
              "календарной минуте. Для учебной системы этого достаточно; в промышленном варианте "
              "применяют Lua-скрипт или скользящее окно.")

    s.h2(doc, "8.9. Внутренний ключ и защита межсервисных вызовов")
    s.p(doc, "Внутренние эндпоинты (/api/v1/internal/**) недоступны снаружи: шлюз их не "
              "пропускает, а сервис проверяет заголовок X-Internal-Token. Сравнение выполняется "
              "функцией MessageDigest.isEqual, устойчивой к атаке по времени.")
    s.code(doc, """
String provided = request.getHeader("X-Internal-Token");
if (expectedKey.length == 0 || provided == null
        || !MessageDigest.isEqual(provided.getBytes(UTF_8), expectedKey)) {
    response.setStatus(HttpStatus.UNAUTHORIZED.value());
    return;
}
""")

    s.h2(doc, "8.10. Виртуальные потоки и таймауты")
    s.p(doc, "Сервисы работают на виртуальных потоках Java 21, поэтому Tomcat не ограничен "
              "пулом платформенных потоков: параметр threads.max не является узким местом. "
              "Ограничителями становятся соединения и таймауты. Все внутренние клиенты получили "
              "жёсткие значения: соединение 300 мс, чтение 1 с; шлюз не пропускает запрос дальше "
              "двух попыток.")
    s.table(doc, ["Параметр", "Значение", "Зачем"], [
        ["virtual threads", "включены", "ожидание ввода-вывода не занимает платформенный поток"],
        ["max-connections", "10 000", "сколько соединений принимает Tomcat"],
        ["connect timeout", "300 мс", "быстро отказаться от недоступного сервиса"],
        ["read timeout", "1 с", "не копить зависшие запросы"],
        ["Hikari pool", "20", "согласовано с числом реплик и лимитом БД"],
    ], widths=[5.5, 4.0, 6.5])

    s.h2(doc, "8.11. Внешняя библиотека вместо собственной реализации")
    s.p(doc, "Хэширование токенов сначала было реализовано вручную: MessageDigest, цикл по "
              "байтам, перевод в hex. Такой код легко ошибить и трудно читать. Метод заменён "
              "вызовом Apache Commons Codec, который уже содержит проверенную реализацию.")
    s.code(doc, """
public static String hash(String value) {
    return DigestUtils.sha256Hex(value);
}
""")
    s.p(doc, "Публичный контракт метода не изменился, поэтому остальные классы править не "
              "пришлось; версия зависимости управляется BOM Spring Boot.")

    s.h2(doc, "8.12. Тест на гонку и Testcontainers")
    s.p(doc, "Проверка инварианта «две брони не пересекаются» кодом бесполезна, если её нельзя "
              "воспроизвести. Тест поднимает настоящий PostgreSQL, два потока одновременно "
              "пытаются занять один слот, и проверяется, что успешен ровно один запрос.")
    s.code(doc, """
@Test
void two_overlapping_bookings_conflict() throws Exception {
    var pool = Executors.newFixedThreadPool(2);
    var start = new CountDownLatch(1);
    Callable<Boolean> attempt = () -> {
        start.await();
        try {
            service.create(7L, new BookingRequest(1L, from, to));
            return true;
        } catch (SlotTakenException e) {
            return false;
        }
    };
    var a = pool.submit(attempt);
    var b = pool.submit(attempt);
    start.countDown();
    assertThat(List.of(a.get(), b.get())).containsExactlyInAnyOrder(true, false);
}
""")
    s.p(doc, "Такой тест падает, если ограничение реализовано только проверкой в коде, и "
              "проходит, если оно выражено EXCLUDE-ограничением базы.")

    s.h2(doc, "8.13. Наблюдаемость")
    s.p(doc, "Каждый сервис публикует метрики в формате Prometheus: число запросов, "
              "гистограмму задержек, ошибки, состояние пула соединений, попадания в кэш, паузы "
              "сборщика мусора. Prometheus собирает их по аннотациям подов, Grafana показывает "
              "дашборд, Jaeger принимает трассировки по OTLP.")
    s.code(doc, """
management:
  endpoints.web.exposure.include: health,info,prometheus,metrics
  endpoint.health.probes.enabled: true
  metrics.distribution.percentiles-histogram.http.server.requests: true
  tracing:
    enabled: ${TRACING_ENABLED:false}
    sampling.probability: ${TRACING_SAMPLE:0.1}
""")
    s.p(doc, "Отдельная метрика outbox.unpublished и возраст старейшего события позволяют "
              "заметить проблему с брокером до того, как она станет заметна пользователю.")
