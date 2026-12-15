# -*- coding: utf-8 -*-
import pathlib
from PIL import Image, ImageDraw, ImageFont

OUT = pathlib.Path(__file__).parent
FONT = r"C:\Windows\Fonts\arial.ttf"
BOLD = r"C:\Windows\Fonts\arialbd.ttf"
W, H = 2600, 1500
INK = (28, 32, 40)
MUTED = (90, 98, 110)
BLUE = (37, 99, 235)
LIGHT = (239, 244, 255)
GREY = (246, 247, 249)
LINE = (180, 188, 200)


def font(size, bold=False):
    return ImageFont.truetype(BOLD if bold else FONT, size)


img = Image.new("RGB", (W, H), (255, 255, 255))
d = ImageDraw.Draw(img)


def box(xy, title, subtitle="", fill=LIGHT, border=BLUE, ts=40, ss=28):
    x1, y1, x2, y2 = xy
    d.rounded_rectangle(xy, radius=16, fill=fill, outline=border, width=4)
    tf = font(ts, True)
    tw = d.textlength(title, font=tf)
    d.text(((x1 + x2 - tw) / 2, y1 + 14), title, font=tf, fill=INK)
    if subtitle:
        sf = font(ss)
        lines = subtitle.split("\n")
        total = len(lines) * (ss + 6)
        y = (y1 + y2) / 2 - total / 2 + ss
        for line in lines:
            lw = d.textlength(line, font=sf)
            d.text(((x1 + x2 - lw) / 2, y), line, font=sf, fill=MUTED)
            y += ss + 6


def arrow(start, end, both=False, color=MUTED, width=4):
    d.line([start, end], fill=color, width=width)
    sx, sy = start
    ex, ey = end
    for (px, py, qx, qy) in ((ex, ey, sx, sy), (sx, sy, ex, ey)) if both else ((ex, ey, sx, sy),):
        if abs(px - qx) >= abs(py - qy):
            direction = 1 if px > qx else -1
            d.polygon([(px, py), (px - 18 * direction, py - 10), (px - 18 * direction, py + 10)], fill=color)
        else:
            direction = 1 if py > qy else -1
            d.polygon([(px, py), (px - 10, py - 18 * direction), (px + 10, py - 18 * direction)], fill=color)


tf = font(64, True)
title = "Архитектура SiMu"
d.text(((W - d.textlength(title, font=tf)) / 2, 30), title, font=tf, fill=INK)

# client, edge, gateways
box((1050, 130, 1550, 220), "Клиент", "браузер")
box((1080, 280, 1520, 370), "nginx (edge)", "точка входа, балансировка")
arrow((1300, 220), (1300, 278))

gw = [(730, 1070), (1130, 1470), (1530, 1870)]
for i, (x1, x2) in enumerate(gw):
    box((x1, 425, x2, 525), "api-gateway " + str(i + 1), "JWT, лимиты")
    arrow((1300, 370), ((x1 + x2) / 2, 423))

# bus from gateways to services
d.line([(900, 525), (900, 560)], fill=MUTED, width=4)
d.line([(1300, 525), (1300, 560)], fill=MUTED, width=4)
d.line([(1700, 525), (1700, 560)], fill=MUTED, width=4)
d.line([(670, 560), (1930, 560)], fill=MUTED, width=4)

services = [
    ("auth-service", "вход, токены, OAuth", 490, 850),
    ("user-service", "профиль", 910, 1270),
    ("playlist-service", "плейлисты", 1330, 1690),
    ("music-service", "каталог, S3", 1750, 2110),
]
for name, sub, x1, x2 in services:
    box((x1, 600, x2, 710), name, sub)
    cx = (x1 + x2) / 2
    arrow((cx, 560), (cx, 598))

# resources
box((300, 1000, 900, 1160), "Redis", "лимиты шлюза, токены,\nкэш сервисов", fill=GREY, border=LINE)
box((1000, 1000, 1600, 1160), "Kafka", "события: auth, user,\nplaylist", fill=GREY, border=LINE)
box((1700, 1000, 2300, 1160), "MinIO", "аудиофайлы:\nmusic", fill=GREY, border=LINE)

# service -> redis (cache)
arrow((1090, 710), (500, 998), both=True)
arrow((1510, 710), (650, 998), both=True)
arrow((1930, 710), (800, 998), both=True)
# service -> kafka (events)
arrow((670, 710), (1100, 998), both=True)
arrow((1090, 710), (1300, 998), both=True)
arrow((1510, 710), (1500, 998), both=True)
# music <-> minio
arrow((1930, 710), (2000, 998), both=True)
# gateway -> redis (rate limits, token blacklist)
d.line([(730, 470), (150, 470)], fill=MUTED, width=4)
d.line([(150, 470), (150, 1080)], fill=MUTED, width=4)
arrow((150, 1080), (298, 1080))

note_tf = font(32)
d.text((300, 1245), "PostgreSQL: у каждого сервиса собственная база данных (рисунок 2).",
       font=note_tf, fill=MUTED)
d.text((300, 1300), "Стрелки показывают, какие сервисы используют Redis, Kafka и MinIO.",
       font=note_tf, fill=MUTED)

img.save(OUT / "fig1-architecture.png")
print("fig1 written")
