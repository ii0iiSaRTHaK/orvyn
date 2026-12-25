import unittest
from unittest.mock import patch

from pc_observations import observe


class ObservationTests(unittest.TestCase):
    @patch("pc_observations.os.name", "nt")
    @patch("pc_observations.Desktop.ps")
    def test_crash_rows_are_bounded_and_normalized(self, query):
        query.return_value = [{"label": "Example.exe", "time": "2026-12-01T00:00:00Z",
                               "detail": "Application error", "extra": "omitted"}]
        result = observe("crashes")
        self.assertEqual(result["kind"], "crashes")
        self.assertEqual(result["items"][0]["label"], "Example.exe")
        self.assertNotIn("extra", result["items"][0])
        query.assert_called_once()

    @patch("pc_observations.os.name", "nt")
    @patch("pc_observations.Desktop.ps")
    def test_target_matches_visible_labels(self, query):
        query.return_value = [{"label": "Sound", "x": 12, "y": 34}, {"label": "Display"}]
        result = observe("target", "Sound")
        self.assertEqual(result["items"], [{"label": "Sound", "detail": "Screen position 12, 34"}])
        self.assertEqual(observe("target", "Unknown")["items"], [])

    def test_rejects_unknown_observations(self):
        for value in ("unknown", None, []):
            with self.assertRaises(ValueError):
                observe(value)

    @patch("pc_observations.os.name", "posix")
    def test_requires_windows(self):
        with self.assertRaisesRegex(ValueError, "Windows"):
            observe("audio")


if __name__ == "__main__":
    unittest.main()
