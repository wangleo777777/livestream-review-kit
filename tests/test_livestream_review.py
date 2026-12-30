"""Unit tests for livestream_review. Run: python3 -m unittest discover -s tests"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from livestream_review import (  # noqa: E402
    Session,
    average_session,
    build_insights,
    parse_sessions,
    percent_change,
    render_report,
)

SAMPLE = """date,viewers,orders,revenue,avg_watch_seconds,duration_minutes
2026-12-20,3200,96,8640,78,180
2026-12-21,4100,141,12690,92,195
2026-12-22,3800,118,10620,85,185
"""


def write_csv(text: str) -> Path:
    tmp = tempfile.NamedTemporaryFile(
        "w", suffix=".csv", delete=False, encoding="utf-8"
    )
    tmp.write(text)
    tmp.close()
    return Path(tmp.name)


class TestMetrics(unittest.TestCase):
    def test_conversion_and_per_1000(self):
        s = Session(date="2026-12-20", viewers=2000, orders=100, revenue=9000)
        self.assertAlmostEqual(s.conversion_rate, 0.05)
        self.assertAlmostEqual(s.orders_per_1000_viewers, 50.0)
        self.assertAlmostEqual(s.revenue_per_1000_viewers, 4500.0)
        self.assertAlmostEqual(s.avg_order_value, 90.0)

    def test_zero_division_is_safe(self):
        s = Session(date="2026-12-20", viewers=0, orders=0, revenue=0)
        self.assertEqual(s.conversion_rate, 0.0)
        self.assertEqual(s.revenue_per_1000_viewers, 0.0)
        self.assertEqual(s.avg_order_value, 0.0)

    def test_percent_change(self):
        self.assertAlmostEqual(percent_change(110, 100), 10.0)
        self.assertAlmostEqual(percent_change(90, 100), -10.0)
        self.assertIsNone(percent_change(10, 0))


class TestParsing(unittest.TestCase):
    def test_parse_and_sort(self):
        path = write_csv(SAMPLE)
        sessions = parse_sessions(path)
        self.assertEqual(len(sessions), 3)
        self.assertEqual(sessions[0].date, "2026-12-20")
        self.assertEqual(sessions[-1].viewers, 3800)
        self.assertEqual(sessions[0].avg_watch_seconds, 78)

    def test_missing_column_raises(self):
        path = write_csv("date,viewers\n2026-12-20,100\n")
        with self.assertRaises(ValueError):
            parse_sessions(path)

    def test_bad_number_raises_with_row(self):
        path = write_csv("date,viewers,orders,revenue\n2026-12-20,many,1,10\n")
        with self.assertRaises(ValueError):
            parse_sessions(path)


class TestReport(unittest.TestCase):
    def test_average_session(self):
        sessions = parse_sessions(write_csv(SAMPLE))
        avg = average_session(sessions)
        self.assertAlmostEqual(avg.viewers, (3200 + 4100 + 3800) / 3)

    def test_report_contains_sections(self):
        sessions = parse_sessions(write_csv(SAMPLE))
        report = render_report(sessions)
        self.assertIn("Latest session", report)
        self.assertIn("Comparison", report)
        self.assertIn("All sessions", report)
        self.assertIn("Insights", report)
        self.assertIn("2026-12-22", report)

    def test_single_session_insight(self):
        sessions = parse_sessions(
            write_csv("date,viewers,orders,revenue\n2026-12-20,1000,30,2700\n")
        )
        insights = build_insights(sessions)
        self.assertEqual(len(insights), 1)
        self.assertIn("one session", insights[0].lower())


if __name__ == "__main__":
    unittest.main()
