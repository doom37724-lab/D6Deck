"""
d6drift - talks to Driftdock (the glass pill and dock for Windows 11), when it is on this PC.

Driftdock listens on a line inside Windows (a named pipe): one short order goes in, one line of
JSON comes back that says how things are now. Nothing goes over the network.
https://github.com/doom37724-lab/Driftdock (needs version 0.6 or newer)
"""
import json
import os
import subprocess
import threading
import time

# What a Driftdock key can do: name -> (words for the settings window, the order that is sent).
# {app} and {step} are filled in from the key.
DO = {
    "music": ("Open the music page", "open music"),
    "search": ("Open search", "open search"),
    "files": ("Open the newest files", "open files"),
    "notes": ("Open copied texts and reminders", "open notes"),
    "quick": ("Open quick controls", "open quick"),
    "weather": ("Open the weather", "open weather"),
    "start": ("Open the Start menu", "start"),
    "graphics": ("Turn graphics on / off", "graphics"),
    "scene": ("Next picture on the desktop", "scene"),
    "video": ("Video mode on / off (hides private things)", "video"),
    "app_volume": ("Turn one app up or down", "volume {step:+d} {app}"),
    "app_mute": ("Mute / unmute one app", "mute {app}"),
}
SCENES = {"off": "Off", "bars": "Bars", "glow": "Glow", "ring": "Ring"}
EXE = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Driftdock\Driftdock.exe")


def pipe_path():
    import ctypes
    sid = ctypes.c_ulong()
    ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(sid))
    return rf"\\.\pipe\Driftdock-{sid.value}"


def order_for(action):
    """The line to send for this key's action."""
    do = action.get("do")
    if do not in DO:
        raise ValueError("This key doesn't say what Driftdock should do")
    app = " ".join(str(action.get("app") or "").split())[:80]
    if do in ("app_volume", "app_mute") and not app:
        raise ValueError("This key doesn't say which app")
    try:
        step = max(-50, min(50, int(action.get("step") or 5)))
    except (TypeError, ValueError):
        step = 5
    return DO[do][1].format(app=app, step=step)


def send(line, path=None):
    """Send one order and return the answer. OSError when Driftdock isn't running (or is older)."""
    path = path or pipe_path()
    for left in (2, 1, 0):   # between two orders the line is gone for a moment
        try:
            with open(path, "r+b", buffering=0) as f:
                f.write((line + "\n").encode("utf-8"))
                got = b""
                while not got.endswith(b"\n") and len(got) < 65536:
                    part = f.read(4096)
                    if not part:
                        break
                    got += part
            answer = json.loads(got.decode("utf-8"))
            if not isinstance(answer, dict):
                raise OSError("Driftdock gave an odd answer")
            return answer
        except (ValueError, OSError) as e:
            if left == 0:
                raise OSError(f"Driftdock did not answer ({e})") from e
            time.sleep(0.08)


def running():
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Driftdock.exe", "/NH"], capture_output=True,
                             text=True, timeout=10, creationflags=0x08000000).stdout
        return "driftdock.exe" in out.lower()
    except (OSError, subprocess.SubprocessError):
        return False


class Driftdock:
    """How Driftdock is right now, looked at every 2 seconds, but only while a key shows it."""

    EVERY, UNSEEN = 2.0, 6.0

    def __init__(self):
        self.state = None        # the last answer, None while Driftdock isn't there
        self.asked = 0.0
        self.stop_flag = False
        self._wake = threading.Event()
        self._thread = None

    def get(self):
        self.asked = time.monotonic()
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True, name="driftdock")
            self._thread.start()
        self._wake.set()
        return self.state

    def app(self, name):
        """{"name", "level", "muted"} of the app whose name was meant, or None."""
        name = str(name or "").strip().lower()
        apps = (self.state or {}).get("apps") or []
        if not name:
            return None
        return next((a for a in apps if a["name"].lower() == name),
                    next((a for a in apps if name in a["name"].lower()), None))

    def press(self, action):
        line = order_for(action)
        try:
            answer = send(line)
        except OSError:
            self.state = None
            if running() or not os.path.exists(EXE):
                raise                            # too old, or not on this PC
            subprocess.Popen(["explorer.exe", EXE])   # through Explorer, so it stays when D6Deck stops
            return
        self.state = answer
        if not answer.get("ok"):
            raise OSError("Driftdock can't do that right now (is the app open, or a game full screen?)")

    def _run(self):
        while not self.stop_flag:
            if time.monotonic() - self.asked > self.UNSEEN:
                self._wake.clear()
                self._wake.wait(30)
                continue
            try:
                self.state = send("status")
            except OSError:
                self.state = None
            time.sleep(self.EVERY)
