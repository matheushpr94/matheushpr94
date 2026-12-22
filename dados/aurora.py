"""Gera o calendário e a constelação da Chapada offline. Uso: python dados/aurora.py calendario.json"""

import argparse
import itertools
import json
import random
import sys
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from math import cos, exp, pi, sin
from pathlib import Path
from time import perf_counter

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

SIZE = (1200, 454)
VIDEO = (968, 366)
FRAMES, FPS = 144, 12

MONTHS = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]


def calendar_days(obj):
    """Aceita o calendário avulso ou a resposta GraphQL completa."""
    if obj.get("errors"):
        raise ValueError("resposta GraphQL com erros")
    obj = obj.get("data", obj)
    obj = obj.get("user", obj.get("viewer", obj))
    obj = obj.get("contributionsCollection", obj)
    calendar = obj.get("contributionCalendar", obj)
    days = {}
    for week in calendar["weeks"]:
        for entry in week["contributionDays"]:
            day = date.fromisoformat(entry["date"])
            n = entry["contributionCount"]
            if type(n) is not int or n < 0 or day in days:
                raise ValueError(f"contagem inválida ou data repetida em {day}")
            days[day] = n
    if not days:
        raise ValueError("calendário vazio")
    total = sum(days.values())
    if calendar.get("totalContributions", total) != total:
        raise ValueError("totalContributions diverge da soma dos dias")
    return days


def labels(days):
    def format_day(d):
        return f"{d.day:02} {MONTHS[d.month - 1]} {d.year}"

    total = sum(days.values())
    noun = "contribuição" if total == 1 else "contribuições"
    return (
        f"{total:,} {noun}".replace(",", "."),
        f"{format_day(min(days))} — {format_day(max(days))}",
    )


@dataclass
class Calendar:
    title: str
    period: str
    # Posição, faixa de cor e índice da estrela de destino.
    dots: list[tuple[float, float, int, int]]
    # Posição, legenda e contagem mensal.
    points: list[tuple[float, float, str, int]]
    ticks: list[tuple[float, str]]
    peak: int


def level(n):
    return 0 if not n else 1 + sum(n > a for a in (4, 14, 37, 85))


def layout(days):
    "Agrupa por mês civil, mantendo separados os dois dezembros de um ano móvel."
    first = min(days)
    start = first - timedelta(days=(first.weekday() + 1) % 7)
    last = (max(days) - start).days // 7

    def xweek(i):
        return 600 if not last else 63 + 1074 * i / last

    totals = {}
    for day, n in sorted(days.items()):
        key = (day.year, day.month)
        totals[key] = totals.get(key, 0) + n
    indices = {key: i for i, key in enumerate(totals)}
    peak = max(totals.values())
    # Usa uma só escala para todos os pontos. Reserva o canto esquerdo para o título.
    scale = 154 / max(1, peak)
    stars = []
    for i, ((year, month), total) in enumerate(totals.items()):
        x = 600 if len(totals) == 1 else 64 + 1072 * i / (len(totals) - 1)
        if x < 550 and total:
            scale = min(scale, 87 / total)
        label = MONTHS[month - 1]
        if i in (0, len(totals) - 1):
            label += f"/{year % 100:02}"
        stars.append((x, label, total))
    points = [(x, 237 - scale * total, label, total) for x, label, total in stars]
    dots = []
    for day, n in sorted(days.items()):
        week, row = divmod((day - start).days, 7)
        dots.append((xweek(week), 274 + row * 17.61, level(n), indices[day.year, day.month]))
    ticks = []
    for i in range(last + 1):
        mid = start + timedelta(days=7 * i + 3)
        if mid.day <= 7 and i < last:
            ticks.append((xweek(i), MONTHS[mid.month - 1]))
    if not ticks:
        ticks = [(600, MONTHS[first.month - 1])]
    return Calendar(*labels(days), dots, points, ticks, peak)


@lru_cache(maxsize=64)
def font(name, size):
    try:
        return ImageFont.truetype(name + ".ttf", size * 2)
    except OSError:
        return ImageFont.load_default(size=size * 2)


def text(draw, xy, value, size, fill, name="DejaVuSans-Bold", anchor="la", max_width=None):
    face = font(name, size)
    if max_width and face.getlength(value) > 2 * max_width:
        face = font(name, max(8, int(size * 2 * max_width / face.getlength(value))))
    draw.text(tuple(round(a * 2) for a in xy), value, font=face, fill=fill, anchor=anchor)


def timeline(draw, ticks):
    for x, label in ticks:
        draw.line((2 * x, 814, 2 * x, 824), "#5682b8", 3)
        text(draw, (x, 416), label, 18, "#bcd6f9", "DejaVuSansMono", "mt")


def rgb(c):
    return tuple(bytes.fromhex(c))


def mix(a, b, f):
    return tuple(min(255, max(0, int(v + (w - v) * f))) for v, w in zip(a, b))


def glow(im, r=3, brightness=0.228):
    g = im.resize((300, 114), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(r))
    return ImageChops.add(im, g.point(lambda v: max(0, (v - 17) * brightness)).resize(im.size))


X = np.arange(1200, dtype="float32")[None, :]
Y = np.arange(454, dtype="float32")[:, None]


def gradient(colors):
    return (
        np.stack(
            [
                np.interp(np.arange(454), [j for j, c in colors], [rgb(c)[k] for j, c in colors])
                for k in range(3)
            ],
            axis=1,
        ).astype("float32")[:, None, :]
        + 0 * X[:, :, None]
    )


def spot(a, x, y, w, h, c):
    a += np.exp(-(((X - x) / w) ** 2) - ((Y - y) / h) ** 2)[:, :, None] * np.array(
        c, dtype="float32"
    )


def canvas(a):
    return Image.fromarray(a.clip(0, 255).astype("uint8")).resize(
        (2400, 908), Image.Resampling.BICUBIC
    )


def finish(im):
    return im.resize(SIZE, Image.Resampling.LANCZOS)


def line2(d, pts, c, w=1):
    d.line([(round(x * 2), round(y * 2)) for x, y in pts], c, max(1, int(2 * w)), joint="curve")


def poly2(d, pts, c):
    d.polygon([(round(x * 2), round(y * 2)) for x, y in pts], c)


def circle(d, x, y, r, c):
    d.ellipse((round(2 * (x - r)), round(2 * (y - r)), round(2 * (x + r)), round(2 * (y + r))), c)


def palm(d, x, y, h, c, t=0):
    r = random.Random(int(x * 11))
    lean = 0.042 * h * sin(x * 194)
    line2(d, [(x, y), (x + lean * 0.35, y - h * 0.65), (x + lean, y - h)], c, h * 0.037)
    x += lean
    y -= h
    for j in range(11):
        k = (j - 5) / 56
        poly2(
            d,
            [
                (x, y),
                (x + (k - 0.022) * h, y - h * 0.125),
                (x + k * h, y - h * r.uniform(0.169, 0.241)),
                (x + (k + 0.017) * h, y - h * 0.117),
            ],
            c,
        )
    for i in range(24):
        side = 1 if i % 2 == 1 else -1
        dx = r.uniform(0.08, 0.261) * h * side
        dy = r.uniform(-0.218, 0.117) * h
        end = dx + 0.017 * h * sin(t + i * 0.1)
        a = (x + dx * 0.394, y + dy * 0.673 - h * 0.061)
        e = (x + end, y + dy)
        poly2(d, [(x, y), a, e, (a[0], a[1] + h * r.uniform(0.024, 0.089))], c)
        for k in range(9):
            f = k / 9
            pt = (a[0] * (1 - f) + e[0] * f, a[1] * (1 - f) + e[1] * f)
            line2(
                d,
                [pt, (pt[0] + 0.018 * h * side, pt[1] + h * r.uniform(0.023, 0.113) * (1 - f))],
                c,
                0.8,
            )


def contour(points, seed=0, rough=1):
    base = np.interp(X[0], [i for i, j in points], [j for i, j in points])
    rng = np.random.default_rng(seed)
    for size, amount in [(53, 2.61), (18, 1.35), (4, 0.74), (1, 0.39)]:
        xs = np.arange(0, 1200 + size, size)
        base += rough * np.interp(X[0], xs, rng.normal(0, amount, len(xs)))
    return base


def ridge(d, yy, c):
    poly2(d, [(0, 454)] + list(enumerate(yy)) + [(1200, 454)], c)


baleia = [
    (0, 194),
    (90, 189),
    (198, 187),
    (238, 181),
    (339, 180),
    (443, 201),
    (504, 194),
    (536, 186),
    (573, 183),
    (630, 162),
    (650, 152),
    (676, 142),
    (703, 119),
    (719, 117),
    (751, 118),
    (782, 121),
    (803, 127),
    (828, 143),
    (856, 171),
    (889, 185),
    (934, 188),
    (971, 182),
    (1050, 158),
    (1081, 148),
    (1199, 149),
]
ridges = [
    contour(p, j)
    for j, p in enumerate(
        [
            [
                (0, 141),
                (62, 146),
                (176, 143),
                (210, 159),
                (259, 160),
                (338, 174),
                (467, 163),
                (546, 178),
                (689, 155),
                (795, 148),
                (935, 163),
                (1009, 153),
                (1104, 123),
                (1200, 125),
            ],
            baleia,
            [
                (0, 182),
                (119, 186),
                (259, 193),
                (367, 198),
                (513, 217),
                (690, 185),
                (783, 180),
                (945, 208),
                (1030, 198),
                (1200, 165),
            ],
            [(0, 187), (207, 202), (342, 213), (527, 223), (868, 211), (1054, 194), (1200, 197)],
        ]
    )
]


def smooth(v):
    v = min(1, max(0, v))
    return v * v * (3 - 2 * v)


def span(u, a, b):
    return smooth((u - a) / (b - a))


def color(a, b, v):
    return mix(rgb(a), rgb(b), v)


# Gera os quatro céus uma única vez. As sementes mantêm os detalhes fixos entre quadros.
@lru_cache(maxsize=1)
def skies():
    suns = gradient(
        [(0, "202143"), (63, "894369"), (125, "ef694f"), (167, "ffb34e"), (233, "ffde7c")]
    )
    spot(suns, 522, 151, 228, 104, (129, 54, 16))
    spot(suns, 120, 32, 411, 97, (-91, -52, -49))
    late = gradient(
        [(0, "0a1536"), (75, "323465"), (135, "925282"), (180, "fe7956"), (233, "ffbb5c")]
    )
    spot(late, 618, 169, 321, 42, (55, 24, 9))
    dusk = gradient([(0, "070d2a"), (125, "1b3672"), (221, "735793"), (330, "f28c76")])
    spot(dusk, 136, 41, 311, 101, (-13, -13, -23))
    night = gradient([(0, "040a21"), (137, "132861"), (252, "415c95"), (362, "a47991")])
    spot(night, 669, 240, 287, 141, (-9, 24, 38))
    rng = np.random.default_rng(148)
    cloud = np.zeros((454, 1200), dtype="float32")
    for j in [4, 8, 16, 32, 64, 128, 240]:
        cloud += (
            np.asarray(
                Image.fromarray(rng.random((j, 3 * j), dtype="float32")).resize(
                    (1200, 454), Image.Resampling.BICUBIC
                )
            )
            - 0.27
        ) * 0.33
    nebula = np.exp(-(((X + Y * 0.871 - 840) / 117) ** 2))
    night += cloud[:, :, None] * nebula[:, :, None] * np.array([36, 51, 86], dtype="float32")
    night += rng.random((454, 1200, 1), dtype="float32") * nebula[:, :, None] * 19
    skylist = [canvas(bg) for bg in [suns, late, dusk, night]]
    r = random.Random(349)
    stars = ImageDraw.Draw(skylist[-1])
    for j in range(2480):
        y = r.uniform(0, 343)
        x = 840 - y * 0.871 + r.gauss(0, 94) if j < 1186 else r.uniform(0, 1200)
        if x < 535 and y < 117:
            continue
        circle(stars, x, y, r.uniform(0.2, 0.76), mix((81, 105, 162), (223, 243, 255), r.random()))
    return skylist


grass = contour([(0, 238), (650, 247), (1200, 232)], 4, 0.31)


def skyframe(v, u, t):
    skylist = skies()
    x = 539 + 62 * v + 7 * sin(t)
    y = 137 + 90 * span(v, 0.04, 0.47) + 8 * sin(t)
    w = 0 if v <= 0.267 else 1 if v < 0.581 else 2
    a, b = [(0, 0.267), (0.267, 0.581), (0.581, 1)][w]
    im = Image.blend(skylist[w], skylist[w + 1], span(v, a, b))
    d = ImageDraw.Draw(im)
    if v < 0.5:
        circle(d, x, y, 41, color("fff8bc", "ff916e", span(v, 0.01, 0.48)))
        for j in range(39):
            xx = (173 * j) % 1230 + 18 * sin(t + j * 0.321)
            yy = 66 + j * 17 % 113
            if xx < 431 and yy < 110:
                continue
            c = mix(
                im.getpixel((min(2399, max(0, int(2 * xx))), int(2 * yy))),
                rgb("ffb966"),
                (0.31 + 0.31 * (j % 2)) * (1 - span(v, 0.02, 0.394)),
            )
            line2(d, [(xx, yy), (xx + 24 + j * 7 % 93, yy - 1.34)], c, 0.73 + (j % 4) * 0.22)
    if v > 0.26:
        for j in range(138):
            xx = 1199 * (j * 0.72621 % 1)
            yy = 9 + j * 43 % 279
            if yy < 119 and xx < 535:
                continue
            f = span(v, 0.27 + 0.28 * yy / 280, 0.86)
            if f > 0.038:
                circle(
                    d, xx, yy, (1.084 + sin(t * 3 + j) * 0.742) * f, color("7b83b9", "dbfeff", f)
                )
        for a, b, tm in [(1062, 9, 0.421), (709, 12, 0.608)]:
            f = ((u - tm) % 1) / 0.154
            if f < 1 and v > 0.785:
                for i in range(36):
                    q = f - i * 0.005
                    if q < 0:
                        continue
                    xx = a - 244 * q
                    yy = b + 93 * q
                    z = sin(pi * f) * (1 - i / 36)
                    circle(d, xx, yy, max(0.17, 1.76 * z), mix((60, 88, 134), (216, 255, 252), z))
    if v < 0.42:
        for i in range(7):
            xx = u * 1326 + 707 + i * 23
            if u > 0.65:
                xx = 707 + (u - 1) * 1326 + i * 23
            yy = 53 + abs(i - 3) * 6.17 + 8 * sin(t + i) + 6 * cos(t)
            if xx < 535 or xx > 1206:
                continue
            for k in [-1, 1]:
                f = span(xx, 535, 560) * (1 - span(v, 0.22, 0.42))
                if f > 0.08:
                    line2(
                        d,
                        [
                            (xx, yy),
                            (xx + 3 * k * f, yy - 2 + sin(7 * t + i) * f),
                            (xx + 7 * k * f, yy - 1 + 4 * sin(7 * t + i) * f),
                        ],
                        "#2e1930",
                        1.6 * f,
                    )
    return im


def landscape(im, t, v, tilt, calendar):
    d = ImageDraw.Draw(im)

    def col(day, night):
        return color(day, night, span(v, 0.091, 0.9))

    fore = col("1b1024", "050f24")
    for j, yy in enumerate(ridges):
        h = tilt * (0.92 + 0.035 * j)
        row = yy + h
        fill = col(
            *[
                ("b95057", "4c5289"),
                ("733354", "252957"),
                ("4a2141", "161c41"),
                ("2a142e", "0c1633"),
            ][j]
        )
        ridge(d, row, fill)
        if j == 1:
            for i in range(676, 831, 3):
                p = row[i]
                dx = (i - 772) / 3
                poly2(
                    d,
                    [(i, p + 2), (i + 4, p + 2), (i + dx, p + 16 + 11 * sin(i * 0.49) ** 2)],
                    col("8b3f4f", "2c315e"),
                )
        if j == 2:
            for i in range(18):
                palm(d, 380 + i * 9, int(row[380 + i * 9] + 3), 20 + 8 * sin(i * 9), fill, t)
    h = tilt * 1.048
    for j in range(39):
        x = j * 33
        yy = 224 + 6 * cos(x * 0.01) + h
        line2(d, [(x, yy), (x + 76, yy - 2)], col("713745", "20204a"), 1)
    for x, hh in [
        (42, 85),
        (115, 45),
        (194, 62),
        (254, 49),
        (887, 52),
        (937, 78),
        (998, 121),
        (1041, 92),
        (1124, 145),
        (1185, 73),
    ]:
        palm(d, x, 245 + h, hh, col("211428", "0a1230"), t)
    rng = random.Random(959)
    for j in range(1471):
        x = rng.uniform(0, 1200)
        y = 242 + 7 * sin(x / 218) + h
        dx = rng.uniform(-4, 4) + 3 * sin(t * 2 + x * 0.03)
        line2(d, [(x, y + 9), (x + dx, y - rng.uniform(1, 17))], fore, 1.45)
    ridge(d, grass + h, fore)
    for i in range(41):
        x = 100 + 973 * (i * 0.387 % 1) + 12 * sin(t + i)
        y = 221 + 16 * sin(3 * t + 13 * i) + h
        r = (1.2 + 1.11 * cos(2 * t + 5 * i)) * v
        if r > 0.48:
            circle(d, x, y, r, "#ffd076")
    text(d, (38, 14), calendar.title, 42, "#ffffff", max_width=490)
    text(d, (42, 83), calendar.period, 20, col("ffedcf", "cfe1ff"), "DejaVuSansMono")


warm = ["3a233d", "92485a", "c55047", "fa7337", "ffb94c", "fff4ab"]
cool = ["14274b", "3154a3", "468de2", "4ad9da", "98f7e8", "ffe099"]


def daily(im, u, v, g, calendar):
    # Um pequeno atraso entre as fileiras espalha os pontos em voo.
    d = ImageDraw.Draw(im)
    for j, (x, y, k, idx) in enumerate(calendar.dots):
        f = span(g, 0.047 * (j % 7), 0.7 + 0.046 * (j % 7))
        if f > 0.993 or (not k and f > 0.48):
            continue
        tint = color(warm[k], cool[k], v)
        if k:
            tint = mix(
                tint, (255, 255, 209), 0.358 * exp(-((x / 1200 - u * 1.16 + 0.08) ** 2) / 0.002)
            )
        if f > 0.001 and k:
            destx, desty = calendar.points[idx][:2]
            x = x * (1 - f) + destx * f + sin(f * pi) * 17 * sin(j * 1.964)
            y = y * (1 - f) + desty * f + sin(f * pi) * 14 * cos(j * 1.965)
            tint = mix(tint, (193, 233, 255), f)
        w = 17 * (1 - f) ** 3 + 3.1 * f
        h = 12 * (1 - f) ** 3 + 3.1 * f
        d.rounded_rectangle(
            (round(2 * x - w), round(2 * y - h), round(2 * x + w), round(2 * y + h)), 4, tint
        )
    if g < 0.345:
        layer = Image.new("RGBA", im.size)
        timeline(ImageDraw.Draw(layer), calendar.ticks)
        im.paste(layer, mask=layer.getchannel("A").point(lambda c: int(c * (1 - g / 0.345))))


def constellation(im, t, g, calendar):
    points = calendar.points
    layer = Image.new("RGBA", im.size)
    d = ImageDraw.Draw(layer)
    for i, (x, y, label, n) in enumerate(points):
        if i:
            line2(d, [points[i - 1][:2], (x, y)], "#a3eaff", 1.55)
        for yy in range(int(y + 17), 389, 11):
            line2(d, [(x, yy), (x, yy + 2)], "#6687b1", 1)
        text(d, (x, 416), label, 18, "#daeafa", "DejaVuSansMono", "mt")
        c = "#ffdc85" if n and n == calendar.peak else "#c1fff9"
        r = 4.52 + 1.54 * cos(t * 3 + i)
        for a in (0, pi / 2):
            poly2(
                d,
                [
                    (x + cos(q + a) * z, y + sin(q + a) * z)
                    for q, z in [(0, r * 2.21), (pi / 2, 2.58), (pi, r * 2.21), (pi * 1.5, 2.58)]
                ],
                c,
            )
        circle(d, x, y, 4.04, c)
        text(
            d,
            (x, y - 30),
            f"{n:,}".replace(",", "."),
            20,
            "#fff3bd" if n and n == calendar.peak else "#ffffff",
            "DejaVuSans-Bold",
            "mm",
            max_width=77,
        )
    im.paste(layer, mask=layer.getchannel("A").point(lambda c: round(c * g)))


def frame(calendar, u):
    # O dia e a noite se encontram no começo e no fim do ciclo, sem corte.
    t = u * 2 * pi
    night = span(u, 0.081, 0.435) * (1 - span(u, 0.726, 1))
    flight = span(u, 0.223, 0.462) * (1 - span(u, 0.691, 0.944))
    im = skyframe(night, u, t)
    landscape(im, t, night, flight * 134, calendar)
    if flight < 0.998:
        daily(im, u, night, flight, calendar)
    if flight > 0.655:
        constellation(im, t, span(flight, 0.655, 0.985), calendar)
    return glow(finish(im), 1.95, 0.159)


def render(days, output):
    calendar = layout(days)
    output.mkdir(parents=True, exist_ok=True)
    frames = []
    for i in range(FRAMES):
        image = frame(calendar, i / FRAMES)
        if i == 85:
            image.save(output / "aurora.jpg", quality=94, subsampling=0)
        frames.append(image.resize(VIDEO, Image.Resampling.LANCZOS))
    times = [round(i * 1000 / FPS) for i in range(FRAMES + 1)]
    frames[0].save(
        output / "aurora.webp",
        save_all=True,
        append_images=frames[1:],
        duration=[b - a for a, b in itertools.pairwise(times)],
        loop=0,
        quality=80,
        method=4,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("calendar", help="JSON do GitHub ou - para a entrada padrão")
    parser.add_argument(
        "--saida", type=Path, default=Path(__file__).resolve().parents[1] / "perfil"
    )
    args = parser.parse_args()
    start = perf_counter()
    try:
        data = sys.stdin.buffer.read() if args.calendar == "-" else Path(args.calendar).read_bytes()
        days = calendar_days(json.loads(data))
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        parser.error(f"calendário inválido ({exc})")
    render(days, args.saida)
    print(*labels(days), f"{perf_counter() - start:.1f}s", sep=" · ")


if __name__ == "__main__":
    main()
