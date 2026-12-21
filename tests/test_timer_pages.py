"""Timer keys and pages that open by themselves, on a pretend deck (no D6 needed, nothing is saved).
Run with:  py -m unittest discover tests"""
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import d6deck  # noqa: E402
import d6layout  # noqa: E402
import d6look as look  # noqa: E402
import d6ui  # noqa: E402

d6deck.LOG_PATH = Path(tempfile.gettempdir()) / "d6deck-test.log"  # never the real log


class PretendDeck:
    def __getattr__(self, name):
        return lambda *a, **k: None


class PretendLive:
    sl_token = ""
    actions = object()

    def __getattr__(self, name):
        return lambda *a, **k: None


def session(**extra):
    cfg = {**d6deck.DEFAULT_CONFIG, "state": {}, "page": 0, "timers": {},
           "stopwatch": {"running": False, "elapsed": 0.0, "since": None},
           "pages": [{"1": {"widget": "timer", "action": {"type": "timer", "minutes": 5}}}, {}, {}], **extra}
    s = d6deck.Session(PretendDeck(), cfg, PretendLive())
    s.show_page(wipe=False)
    return s


class Timer(unittest.TestCase):
    def test_tap_starts_and_tap_again_stops(self):
        s = session()
        s.press(1)
        left = look.timer_left(s.keys[1], s.cfg)
        self.assertTrue(298 < left <= 300)
        s.press(1)
        self.assertIsNone(look.timer_left(s.keys[1], s.cfg))

    def test_rings_every_3_seconds_then_gives_up(self):
        s = session()
        s.press(1)
        end = s.cfg["timers"][5][0]
        with mock.patch.object(d6deck.fun, "sound") as ring:
            s.tick_timers(end - 1)
            self.assertEqual(ring.call_count, 0)
            for t in range(0, 7):
                s.tick_timers(end + t)
            self.assertEqual(ring.call_count, 3)
            s.tick_timers(end + d6deck.TIMER_RINGS_FOR)
            self.assertEqual(s.cfg["timers"], {})

    def test_tapping_a_ringing_timer_stops_it(self):
        s = session()
        s.cfg["timers"][5] = [time.monotonic() - 2, time.monotonic()]
        s.press(1)
        self.assertEqual(s.cfg["timers"], {})

    def test_odd_minutes_are_made_safe(self):
        for given, want in ((None, 10), ("x", 10), (0, 10), (-5, 1), (999, 180), ("25", 25)):
            self.assertEqual(look.timer_minutes({"minutes": given}), want)

    def test_every_look_draws_every_state(self):
        for theme in look.THEMES:
            for left in (None, 200, 30, -0.1, -0.7):
                cfg = {**d6deck.DEFAULT_CONFIG, "theme": theme,
                       "timers": {} if left is None else {5: [time.monotonic() + left, 0]}}
                k = {"widget": "timer", "action": {"type": "timer", "minutes": 5}}
                look._w_timer(k, cfg, None)  # raises if it can't be drawn
                look.signature(k, cfg, None)


class AutoPages(unittest.TestCase):
    def see(self, s, exe):
        with mock.patch.object(d6deck, "front_app", return_value=exe):
            for _ in range(3):
                s.anims.clear()
                s.next_front_look = 0
                s.follow_front(time.monotonic())

    def test_which_page(self):
        f = d6deck.page_for_app
        self.assertEqual(f("Streamlabs OBS.exe", ["", "streamlabs"], 5), 1)
        self.assertEqual(f("discord.exe", ["", "x9, Discord.exe"], 5), 1)
        self.assertIsNone(f("discord.exe", ["", ""], 5))
        self.assertIsNone(f("discord.exe", ["d"], 5))           # one letter would match almost anything
        self.assertIsNone(f("discord.exe", ["", "discord"], 1))  # that page is gone
        self.assertIsNone(f("", ["a"], 5))
        self.assertIsNone(f("discord.exe", None, 5))

    def test_goes_there_and_back(self):
        s = session(auto_pages=["", "", "discord"])
        self.see(s, "discord.exe")
        self.assertEqual(s.page, 2)
        self.see(s, "chrome.exe")
        self.assertEqual(s.page, 0)

    def test_from_one_app_page_to_another_and_back_to_the_start(self):
        s = session(auto_pages=["", "obs64", "discord"])
        self.see(s, "discord.exe")
        self.see(s, "obs64.exe")
        self.assertEqual(s.page, 1)
        self.see(s, "chrome.exe")
        self.assertEqual(s.page, 0)

    def test_a_page_you_chose_yourself_stays(self):
        s = session(auto_pages=["", "", "discord"])
        self.see(s, "discord.exe")
        s.turn_page(8, 2)
        self.see(s, "discord.exe")
        self.assertEqual(s.page, 1)
        self.see(s, "chrome.exe")
        self.assertEqual(s.page, 1)

    def test_off_means_off(self):
        s = session(auto_pages=[])
        with mock.patch.object(d6deck, "front_app") as asked:
            s.follow_front(time.monotonic())
            asked.assert_not_called()

    def test_settings_are_cleaned(self):
        clean = d6ui.clean_settings({"auto_pages": [" obs ", 5, None] + ["x"] * 20}, d6layout.DEFAULT_SETTINGS,
                                    {"auto": ""}, Path("."))
        self.assertEqual(clean["auto_pages"][:3], ["obs", "", ""])
        self.assertEqual(len(clean["auto_pages"]), d6ui.MAX_PAGES)
        self.assertEqual(d6layout.DEFAULT_SETTINGS["auto_pages"], [])
        self.assertEqual(d6ui.clean_action({"type": "timer", "minutes": 900})["minutes"], 180)

    def test_front_app_answers(self):
        self.assertIsInstance(d6deck.front_app(), str)


if __name__ == "__main__":
    unittest.main()
