"""Execute com python -m unittest discover -s dados."""

import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import aurora
from PIL import Image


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
        bars = list(aurora.columns(days))
        self.assertEqual(len(bars), 4)
        self.assertEqual(bars[0][0], bars[2][0])
        self.assertGreater(bars[3][0], bars[2][0])
        self.assertGreater(bars[1][2], bars[3][2])
        self.assertEqual(bars[0][3], 0)

    def test_zero_and_one(self):
        self.assertEqual(aurora.labels(aurora.calendar_days(calendar(1)))[0], "1 contribuição")
        empty = aurora.calendar_days({"contributionCalendar": calendar(0, 0)})
        self.assertEqual(aurora.labels(empty)[0], "0 contribuições")
        self.assertEqual([bar[3] for bar in aurora.columns(empty)], [0, 0])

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
                self.assertEqual((clip.n_frames, clip.info["loop"]), (72, 0))
                duration = 0
                first = clip.tobytes()
                for i in range(clip.n_frames):
                    clip.seek(i)
                    clip.load()
                    duration += clip.info["duration"]
                    if i == 36:
                        self.assertNotEqual(first, clip.tobytes())
                self.assertEqual(duration, 4800)


if __name__ == "__main__":
    unittest.main()
