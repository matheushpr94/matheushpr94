"""Execute com python -m unittest discover -s dados."""

import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

import aurora


def calendar(*counts):
    start = date(2024, 2, 29)
    days = [
        {"date": (start + timedelta(days=i)).isoformat(), "contributionCount": n}
        for i, n in enumerate(counts)
    ]
    return {"weeks": [{"contributionDays": days[:3]}, {"contributionDays": days[3:]}]}


class AuroraTest(unittest.TestCase):
    def test_graphql_and_partial_weeks(self):
        data = calendar(0, 1000, 0, 2)
        data["totalContributions"] = 1002
        data["weeks"].reverse()
        collection = {"contributionCalendar": data}
        response = {"data": {"user": {"contributionsCollection": collection}}}
        days = aurora.calendar_days(response)
        self.assertEqual(aurora.labels(days), ("1.002 contribuições", "29 FEV 2024 — 03 MAR 2024"))
        layout = aurora.layout(days)
        self.assertEqual(layout, aurora.layout(dict(reversed(list(days.items())))))
        dots = layout.dots
        self.assertEqual(len(dots), 4)
        self.assertEqual(dots[0][0], dots[2][0])
        self.assertGreater(dots[3][0], dots[2][0])
        self.assertGreater(dots[1][2], dots[3][2])
        self.assertEqual(dots[0][2], 0)
        self.assertEqual([dot[3] for dot in dots], [0, 1, 1, 1])
        self.assertEqual([star[3] for star in layout.points], [0, 1002])

    def test_year_boundary(self):
        first = date(2025, 12, 21)
        days = {first + timedelta(days=i): i % 10 for i in range(366)}
        chart = aurora.layout(days)
        self.assertEqual(len(chart.points), 13)
        self.assertEqual(chart.points[0][2], "DEZ/25")
        self.assertEqual(chart.points[-1][2], "DEZ/26")
        self.assertEqual(sum(star[3] for star in chart.points), sum(days.values()))
        self.assertEqual(chart.points[0][3], sum(list(days.values())[:11]))
        self.assertEqual(chart.points[-1][3], sum(list(days.values())[-21:]))
        self.assertEqual([label for x, label in chart.ticks], aurora.MONTHS)
        self.assertEqual(aurora.frame(chart, 0).tobytes(), aurora.frame(chart, 1).tobytes())

    def test_peak_near_title(self):
        chart = aurora.layout({date(2026, 1, 1): 1000, date(2026, 2, 1): 1})
        self.assertGreaterEqual(chart.points[0][1], 150)
        self.assertLess(chart.points[0][1], chart.points[1][1])

    def test_zero_and_one(self):
        self.assertEqual(aurora.labels(aurora.calendar_days(calendar(1)))[0], "1 contribuição")
        empty = aurora.calendar_days({"contributionCalendar": calendar(0, 0)})
        self.assertEqual(aurora.labels(empty)[0], "0 contribuições")
        chart = aurora.layout(empty)
        self.assertEqual([dot[2] for dot in chart.dots], [0, 0])
        self.assertEqual(chart.points, [(64, 237, "FEV/24", 0), (1136, 237, "MAR/24", 0)])
        single = aurora.layout(aurora.calendar_days(calendar(0)))
        self.assertEqual(single.points, [(600, 237, "FEV/24", 0)])
        self.assertEqual(aurora.frame(chart, 0.6).size, aurora.SIZE)

    def test_invalid_data(self):
        duplicate = calendar(1, 2)
        duplicate["weeks"][0]["contributionDays"][1]["date"] = "2024-02-29"
        for data in (
            calendar(),
            duplicate,
            calendar(-1),
            calendar(True),
            {**calendar(2), "totalContributions": 3},
        ):
            with self.subTest(data=data), self.assertRaises(ValueError):
                aurora.calendar_days(data)

    def test_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            aurora.render(aurora.calendar_days(calendar(0, 2, 7, 1)), root)
            with Image.open(root / "aurora.jpg") as still:
                self.assertEqual((still.format, still.size), ("JPEG", (1200, 454)))
                still.load()
            with Image.open(root / "aurora.webp") as clip:
                self.assertEqual((clip.format, clip.size), ("WEBP", (968, 366)))
                self.assertEqual((clip.n_frames, clip.info["loop"]), (144, 0))
                duration = 0
                first = clip.tobytes()
                for i in range(clip.n_frames):
                    clip.seek(i)
                    clip.load()
                    duration += clip.info["duration"]
                    if i == 85:
                        self.assertNotEqual(first, clip.tobytes())
                self.assertEqual(duration, 12000)


if __name__ == "__main__":
    unittest.main()
