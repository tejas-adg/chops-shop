"""Isolated tests; never write to the live notebook."""
import unittest
from unittest.mock import patch

import bridge

GOOD = {"id": "dfe36f60-83e5-465a-96a9-e4004c697c16", "note": "[Demo] Example."}


class Appends(unittest.TestCase):
    def setUp(self):
        bridge.SEEN.clear()

    @patch("bridge.append_note")
    def test_retry_acknowledges_without_second_write(self, append):
        self.assertEqual(bridge.apply_note(GOOD)["type"], "ack")
        self.assertEqual(bridge.apply_note(GOOD)["type"], "ack")
        self.assertEqual(bridge.apply_note(dict(GOOD, note="different"))["type"], "rejected")
        append.assert_called_once_with(GOOD["note"])

    @patch("bridge.append_note")
    def test_line_and_size_validation(self, append):
        for text in ("\nindented", "\r", "x" * 2049, "\ud800", ""):
            self.assertEqual(bridge.apply_note(dict(GOOD, note=text))["type"], "rejected")
        append.assert_not_called()

    @patch("bridge.append_note", side_effect=[OSError("unavailable"), None])
    def test_failed_write_is_not_acknowledged_or_cached(self, append):
        self.assertEqual(bridge.apply_note(GOOD)["type"], "retry")
        self.assertNotIn(GOOD["id"], bridge.SEEN)
        self.assertEqual(bridge.apply_note(GOOD)["type"], "ack")
        self.assertEqual(append.call_count, 2)

    @patch("bridge.subprocess.check_output", return_value="ext4\n")
    @patch("bridge.os.open")
    def test_disk_fallback_is_forbidden(self, file_open, _findmnt):
        with self.assertRaises(OSError):
            bridge.append_note("sample")
        file_open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
