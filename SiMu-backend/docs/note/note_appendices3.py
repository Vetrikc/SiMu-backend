# -*- coding: utf-8 -*-
import note_style as s


def appendices_more3(doc):
    s.h1(doc, "Приложение Н. Примеры ответов API")
    s.p(doc, "Ответы всех сервисов используют единый конверт: полезная нагрузка и метаданные "
              "страницы либо ошибка с машинным кодом.")
    s.code(doc, """
GET /api/v1/music?limit=2

{
  "items": [
    { "id": 101, "name": "Midnight Drive", "artist": "SiMu Sessions" },
    { "id": 102, "name": "Northern Lights", "artist": "Aurora" }
  ],
  "nextCursor": 102,
  "hasMore": true
}

GET /api/v1/music/999

HTTP/1.1 404 Not Found
{
  "code": "MUSIC_NOT_FOUND",
  "message": "Track not found",
  "requestId": "3f17c2a1-8b4e-4d6f-9c2a-1e5b7d9f0a11"
}

POST /api/v1/auth/signin

HTTP/1.1 401 Unauthorized
{
  "code": "INVALID_CREDENTIALS",
  "message": "Invalid username or password"
}
""")
    s.p(doc, "Клиент различает ошибки по полю code и не зависит от языка сообщения. Текст "
              "показывается из локализованных ресурсов клиента, поэтому один и тот же код может "
              "быть представлен по-разному без изменения серверного контракта.")
    s.p(doc, "Идентификатор запроса requestId совпадает с меткой в логах и трассировке, что "
              "позволяет по скриншоту ошибки найти точный запрос в Jaeger и журнале.")
