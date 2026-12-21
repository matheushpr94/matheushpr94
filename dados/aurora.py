"""Gera o relevo de contribuições offline. Uso: python dados/aurora.py calendario.json"""

import argparse
import itertools
import json
import math
import random
import sys
from datetime import date
from pathlib import Path
from time import perf_counter

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

SIZE = (1200, 454)
VIDEO = (968, 366)
FRAMES, FPS = 72, 15
AA = 2
MONTHS = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"]
COLORS = ("#33466b", "#5d76cb", "#4cbaff", "#39e5c9", "#bb94ff", "#ff998c")
# Base, face iluminada, topo e reflexo na quina de cada coluna.
TONES = (
    ("020922", "041537", "092954", "061636"),
    ("091543", "3557a6", "92aae2", "779bf2"),
    ("031c43", "1966ad", "86b9e7", "53baff"),
    ("002039", "0c8f98", "89d4cc", "2efadb"),
    ("16155c", "684fb3", "b2a7f1", "af8cff"),
    ("30216b", "d54e71", "eab197", "ff9d93"),
)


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
    return (f"{total:,} {noun}".replace(",", "."), f"{format_day(min(days))} — {format_day(max(days))}")


def columns(days):
    start = min(days)
    offset = (start.weekday() + 1) % 7  # Semanas começam no domingo.
    last = ((max(days) - start).days + offset) // 7
    spacing = min(1, 52 / max(1, last))
    peak = max(days.values()) or 1
    for day, n in sorted(days.items()):
        week, row = divmod((day - start).days + offset, 7)
        x, y = (week - last / 2) * spacing, (3 - row) * 1.35
        # Escala logarítmica do relevo original, relativa ao pico do período.
        value = 131.8 * math.log1p(10 * n / peak) / math.log(11)
        level = 0 if not n else 1 + sum(value > t for t in (10.4, 34.4, 75.4, 106.4))
        yield x, y, 0.135 + 0.069 * value, level, 0.449 * spacing


def caption(layer, text, xy, size, width, name, fill):
    try:
        font = ImageFont.truetype(name + ".ttf", size * AA)
    except OSError:
        font = ImageFont.load_default(size * AA)
    box = font.getbbox(text)
    mask = Image.new("L", (box[2] - box[0], box[3] - box[1]))
    ImageDraw.Draw(mask).text((-box[0], -box[1]), text, font=font, fill=255)
    mask = mask.resize((width, round(mask.height / AA)), Image.Resampling.LANCZOS)
    ink = Image.new("RGBA", mask.size, fill)
    ink.putalpha(mask)
    layer.alpha_composite(ink, xy)


def overlay(days):
    layer = Image.new("RGBA", SIZE)
    # O degradê mantém o título legível mesmo se os picos estiverem à esquerda.
    mask = Image.new("L", (60, 23))
    for x in range(60):
        for y in range(23):
            a = min(1, max(0, (29 - x) / 8), max(0, (8 - y) / 3))
            mask.putpixel((x, y), int(245 * a))
    layer.paste("#020b1b", (0, 0, *SIZE), mask.resize(SIZE))
    title, period = labels(days)
    caption(
        layer,
        title,
        (40, 33),
        46,
        min(524, 250 + 33 * len(title.split()[0])),
        "DejaVuSans-Bold",
        "#f5f9ff",
    )
    caption(layer, period, (42, 92), 21, 316, "DejaVuSansMono", "#b9d6f6")
    for text, x, width in (("Menos", 799, 52), ("Mais", 1114, 42)):
        caption(layer, text, (x, 406), 18, width, "DejaVuSansMono", "#e0edff")
    draw = ImageDraw.Draw(layer)
    for i, color in enumerate(COLORS):
        x = 878 + 38 * i
        draw.rounded_rectangle((x, 400, x + 28, 421), 3, color)
    return layer


def camera(u):
    angle = -0.117 + 0.049 * math.sin(math.tau * u)
    elevation = 0.621 + 0.111 * math.cos(math.tau * u)
    s, c = math.sin(angle), math.cos(angle)
    scale = AA * SIZE[0] / 60.4
    sy, sz = scale * math.sin(elevation), scale * math.cos(elevation)

    def project(x, y, z=0):
        return (AA * 600 + scale * (c * x + s * y), AA * 227 + sy * (s * x - c * y) - sz * (z - 3.34))

    return project


def platform(draw, p, sweep):
    for x in range(-41, 42, 2):
        draw.line([p(x, -32, -0.75), p(x, 32, -0.75)], "#12355b")
    for y in range(-26, 27, 2):
        draw.line([p(-45, y, -0.75), p(45, y, -0.75)], "#194679")
    for r in (28.4, 29.5, 32.6, 33.1, 37.2):
        draw.line([p(r * math.cos(i / 64), r * math.sin(i / 64), -0.74) for i in range(404)], "#164375")

    def plate(z, color, pad=0):
        w, d = 27.47 + pad, 5.7 + pad
        draw.polygon([p(x, y, z) for x, y in ((-w, d), (w, d), (w, -d), (-w, -d))], color)

    plate(-0.92, "#000410", 0.28)
    plate(-0.71, "#020616")
    plate(-0.53, "#2859a3")
    plate(-0.46, "#020519")
    plate(-0.06, "#122853")
    plate(0, "#06132c")
    for sign in (-1, 1):
        for x in range(-26, 27):
            major = x % 4 == 0
            draw.line(
                [p(x, sign * 5.51), p(x, sign * (5.05 if major else 5.3))],
                "#d9f1ff" if major else "#235593",
                AA,
            )
        for end in (-1, 1):
            draw.line(
                [p(26.3 * end, 5.5 * sign), p(27.21 * end, 5.5 * sign), p(27.21 * end, 4.44 * sign)],
                "#ffc68e",
                AA * 2,
            )
    if abs(sweep) < 27.3:
        draw.line([p(sweep, -5.56), p(sweep, 5.56)], "#fff2bc", AA * 2)

    rng = random.Random(94)
    for _ in range(123):
        x, y, z = rng.uniform(-30, 30), rng.uniform(-2, 9), rng.uniform(1, 11)
        a, b = p(x, y, z)
        r = rng.uniform(0.4, 1.4)
        draw.ellipse((a - r, b - r, a + r, b + r), rng.choice(("#69aeff", "#ffd5b2", "#e8faff")))


SHADES = 64


def ramp(bottom, top, brightness):
    low, high = bytes.fromhex(bottom), bytes.fromhex(top)
    return [
        tuple(round(brightness * (a + (b - a) * i / (SHADES - 1))) for a, b in zip(low, high))
        for i in range(SHADES)
    ]


PALETTE = [(ramp(b, f, 1), ramp(b, f, 0.65), "#" + t, "#" + edge) for b, f, t, edge in TONES]


def tower(draw, p, bar, u, sweep):
    x, y, height, level, half = bar
    rise = min(1, max(0, (1.16 * u - 0.31 * (x + 26) / 52 - 0.005 * (3 - y / 1.35)) / 0.255))
    fall = max(0, (u - 0.846) / 0.154)
    height *= 1 - 0.72 * ((1 - rise) ** 3 + fall**2 * (3 - 2 * fall))
    front, side, roof, edge = PALETTE[level]
    if level and abs(sweep - x + y * 0.121 / 1.35) < 0.704:
        roof = "#fff5cf"

    a, b = x - half, x + half
    c, d = y - 0.607, y + 0.607
    # As duas faces visíveis recebem um degradê da base ao topo.
    left, mid, right = p(a, d), p(a, c), p(b, c)
    steps = min(SHADES, 1 + int(height * 12))
    for i in range(1, steps + 1):
        z = height * i / steps
        l, m, r = p(a, d, z), p(a, c, z), p(b, c, z)
        k = SHADES * i // steps - 1
        draw.polygon((left, mid, m, l), side[k])
        draw.polygon((mid, right, r, m), front[k])
        left, mid, right = l, m, r
    if height > 1:
        draw.line((p(a + 0.055, c, 0.13), p(a + 0.055, c, height)), edge, 1)
    draw.polygon((left, mid, right, p(b, d, height)), roof)
    draw.line((left, mid, right), edge, AA)


def reflections(p, sweep):
    # Reflexos difusos das luzes laterais e da faixa móvel no piso.
    lights = Image.new("RGB", (150, 57))
    draw = ImageDraw.Draw(lights)
    for x, color in [(-19, "#013875"), (17, "#291759"), (sweep, "#6b4018")]:
        if abs(x) > 27:
            continue
        a, b = (v / (AA * 8) for v in p(x, -10, -0.75))
        draw.ellipse((a - 9, b - 5, a + 9, b + 5), color)
    return lights.filter(ImageFilter.GaussianBlur(6)).resize(SIZE)


def frame(bars, layer, u):
    canvas = Image.new("RGB", tuple(n * AA for n in SIZE), "#020b1b")
    draw = ImageDraw.Draw(canvas)
    p = camera(u)
    sweep = -30 + 60 * min(1, u / 0.87)
    platform(draw, p, sweep)
    # A câmera fica à esquerda e à frente. As fileiras distantes vêm primeiro.
    for bar in bars:
        tower(draw, p, bar, u, sweep)
    image = canvas.resize(SIZE, Image.Resampling.LANCZOS)
    small = image.resize((300, 114)).filter(ImageFilter.GaussianBlur(3))
    glow = small.point(lambda v: max(0, (v - 18) * 0.14)).resize(SIZE)
    image = ImageChops.add(image, ImageChops.add(glow, reflections(p, sweep)))
    image.paste(layer, mask=layer)
    return image


def render(days, output):
    layer = overlay(days)
    bars = sorted(columns(days), key=lambda b: (-b[1], -b[0]))
    output.mkdir(parents=True, exist_ok=True)
    frames = []
    for i in range(FRAMES):
        image = frame(bars, layer, i / FRAMES)
        if i == 46:
            image.save(output / "aurora.jpg", quality=93, subsampling=0)
        frames.append(image.resize(VIDEO, Image.Resampling.LANCZOS))
    times = [round(i * 1000 / FPS) for i in range(FRAMES + 1)]
    frames[0].save(
        output / "aurora.webp",
        save_all=True,
        append_images=frames[1:],
        duration=[b - a for a, b in itertools.pairwise(times)],
        loop=0,
        quality=78,
        method=4,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("calendar", help="JSON do GitHub ou - para a entrada padrão")
    parser.add_argument("--saida", type=Path, default=Path(__file__).resolve().parents[1] / "perfil")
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
