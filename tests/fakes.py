"""A pretend D6Deck for trying the settings window: py -3.14 d6ui.py --demo
It starts from the standard buttons and never saves, connects or changes anything."""
import copy

import d6deck


class DemoHost(d6deck.Host):
    def __init__(self):
        self.kept = self.defaults()
        self.starts = False

    def load(self):
        return copy.deepcopy(self.kept)

    def save(self, pages, settings):
        self.kept = copy.deepcopy({"pages": pages, "settings": settings})

    def open_apps(self):
        return ["discord", "obs64", "spotify"]

    def running(self):
        return True

    def control(self, what):
        pass

    def startup(self, enable=None):
        self.starts = self.starts if enable is None else enable
        return self.starts

    def check_update(self):
        return None

    def log_tail(self, *a, **k):
        return []

    def twitch_account(self):
        return None

    def twitch_connect_start(self, client_id):
        raise ValueError("Not in the demo")

    def twitch_disconnect(self):
        pass

    def streamlabs_sources(self):
        return []

    def set_saver_file(self, src):
        raise ValueError("Not in the demo")

    def set_offscreen(self, path):
        raise ValueError("Not in the demo")
