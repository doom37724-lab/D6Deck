"""Driftdock keys, without Driftdock (nothing is sent anywhere).
Run with:  py -m unittest discover tests"""
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import d6deck  # noqa: E402
import d6drift as drift  # noqa: E402
import d6layout  # noqa: E402
import d6look as look  # noqa: E402
import d6ui  # noqa: E402

STATE = {"ok": True, "graphics": True, "scene": "ring", "video": False,
         "weather": {"now": 53, "words": "Partly cloudy", "sky": "partly", "light": True},
         "apps": [{"name": "Discord", "level": 55, "muted": False}, {"name": "Spotify", "level": 80, "muted": True}]}


class Line(io.BytesIO):
    """The pipe: remembers what was written, and reads back a ready answer."""
    def __init__(self, answer):
        super().__init__(answer)
        self.sent = b""

    def write(self, b):
        self.sent += b
        return len(b)


class Live:
    def __init__(self, state):
        self.dd = drift.Driftdock()
        self.dd.state = state
        self.dd.get = lambda: self.dd.state

    def driftdock(self):
        return self.dd


CFG = {**d6deck.DEFAULT_CONFIG, "theme": "neon", "page": 0, "pages": [{}]}


class DriftdockKeys(unittest.TestCase):
    def test_orders(self):
        self.assertEqual(drift.order_for({"do": "weather"}), "open weather")
        self.assertEqual(drift.order_for({"do": "app_volume", "app": "Discord", "step": "-5"}), "volume -5 Discord")
        self.assertEqual(drift.order_for({"do": "app_volume", "app": " Voice \n chat "}), "volume +5 Voice chat")
        for bad in ({}, {"do": "format"}, {"do": "app_mute"}):
            with self.assertRaises(ValueError):
                drift.order_for(bad)

    def test_send_and_answer(self):
        line = Line((json.dumps(STATE) + "\n").encode())
        with mock.patch("builtins.open", return_value=line):
            self.assertEqual(drift.send("status", "x")["scene"], "ring")
        self.assertEqual(line.sent, b"status\n")

    def test_no_driftdock(self):
        with mock.patch("builtins.open", side_effect=FileNotFoundError), mock.patch("time.sleep"):
            with self.assertRaises(OSError):
                drift.send("status", "x")
        for answer in (b"", b"hello\n", b"[1]\n"):
            with mock.patch("builtins.open", side_effect=lambda *a, **k: Line(answer)), mock.patch("time.sleep"):
                with self.assertRaises(OSError):
                    drift.send("status", "x")

    def test_a_press_opens_driftdock_when_it_is_closed(self):
        d = drift.Driftdock()
        with mock.patch.object(drift, "send", side_effect=OSError), mock.patch.object(drift, "running", return_value=False), \
                mock.patch("os.path.exists", return_value=True), mock.patch("subprocess.Popen") as go:
            d.press({"do": "music"})
        self.assertEqual(go.call_args[0][0][0], "explorer.exe")

    def test_action_reaches_driftdock(self):
        live = Live(STATE)
        with mock.patch.object(drift, "send", return_value={**STATE, "graphics": False}) as sent:
            d6deck.run_action({"type": "driftdock", "do": "graphics"}, live)
        sent.assert_called_once_with("graphics")
        self.assertFalse(live.dd.state["graphics"])

    def test_every_key_draws(self):
        for state in (STATE, None, {**STATE, "weather": None, "video": True}, {**STATE, "graphics": False, "apps": []}):
            for theme in ("neon", "vivid", "mono", "classic"):
                for k in d6layout.DRIFTDOCK_PAGE.values():
                    cfg, live = {**CFG, "theme": theme}, Live(state)
                    look.signature(k, cfg, live)
                    self.assertEqual(look.render_image(k, cfg, live).size[0], look.render_image({"label": "x"}, cfg, live).size[0])

    def test_settings_window_accepts_them(self):
        for k in d6layout.DRIFTDOCK_PAGE.values():
            if k["action"]["type"] == "driftdock":
                self.assertEqual(d6ui.clean_action(k["action"])["do"], k["action"]["do"])
        with self.assertRaises(d6ui.Problem):
            d6ui.clean_action({"type": "driftdock", "do": "app_mute", "app": " "})


if __name__ == "__main__":
    unittest.main()
