"""
d6stream - streaming keys: Streamlabs Desktop mute keys, Twitch live info and mod keys,
and Twitch chat shown across all 15 keys like one big screen.

How each part connects (nothing here needs a browser page or a server):
  Streamlabs  Streamlabs Desktop's local "slobs" pipe. Works on the same PC with no
              token and no setup, as long as Streamlabs is open.
  Twitch chat Twitch's chat server, read anonymously (like a logged-out viewer). Only
              the channel name is needed.
  Twitch info Twitch's API with your own sign-in (viewers, followers, slow mode,
  and mod     emote-only, clear chat). Needs a Client ID from dev.twitch.tv and one
              "Connect Twitch" in the settings window. The sign-in is kept in
              twitch_token.json next to the app, on this PC only.
"""
import collections
import json
import os
import random
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import sys
from PIL import Image, ImageDraw

import d6look as look

BASE = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
TOKEN_PATH = BASE / "twitch_token.json"
SL_PIPE = r"\\.\pipe\slobs"
TWITCH_SCOPES = ["moderator:read:followers", "moderator:manage:chat_settings",
                 "moderator:manage:chat_messages"]

log = print  # d6deck swaps in its own logger


def _match(name, sources):
    """The Streamlabs source called `name`: exact (any case) first, else the first one
    whose name contains it ("mic" finds "Microphone (fifine Microphone)")."""
    want = str(name or "").strip().lower()
    if not want:
        return None
    for s in sources:
        if s["name"].lower() == want:
            return s
    for s in sources:
        if want in s["name"].lower():
            return s
    return None


# ================================================================= Streamlabs Desktop
SL_REMOTE_URL = "ws://127.0.0.1:59650/api/websocket"


class _Pipe:
    """Streamlabs' local pipe: no token, but only when Streamlabs is NOT run as administrator."""

    def __init__(self):
        self.f = open(SL_PIPE, "r+b", buffering=0)
        self.buf = b""

    def send(self, text):
        self.f.write((text + "\n").encode("utf-8"))

    def recv(self):
        while b"\n" not in self.buf:
            part = self.f.read(65536)
            if not part:
                raise OSError("Streamlabs closed the connection")
            self.buf += part
        line, self.buf = self.buf.split(b"\n", 1)
        return line.decode("utf-8")

    def close(self):
        self.f.close()


class _Remote:
    """Streamlabs' Remote Control connection (Settings > Remote Control). Needs its token,
    and works even when Streamlabs runs as administrator."""

    def __init__(self, token):
        import websocket  # pip install websocket-client
        self.ws = websocket.create_connection(SL_REMOTE_URL, timeout=5)
        self.ws.send(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "auth",
                                 "params": {"resource": "TcpServerService", "args": [token]}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get("id") == 1:
                if "error" in r:
                    self.ws.close()
                    raise PermissionError("Streamlabs said the Remote Control token is wrong")
                break

    def send(self, text):
        self.ws.send(text)

    def recv(self):
        return self.ws.recv()

    def close(self):
        self.ws.close()


class Streamlabs(threading.Thread):
    """Talks to Streamlabs Desktop and keeps the list of audio sources (name, muted) up to
    date. The deck only ever reads that list, so a slow or closed Streamlabs can never
    freeze it. Uses the token-free local pipe when it can, else Remote Control."""

    def __init__(self, token=""):
        super().__init__(daemon=True, name="streamlabs")
        self.token = str(token or "").strip()
        self.sources = None  # [{"name", "muted", "resourceId"}], None while not connected
        self.lock = threading.Lock()
        self.conn = None
        self.next_id = 1
        self.asked = 0.0
        self.stop_flag = False
        self.last_err = None

    def _connect(self):
        try:
            return _Pipe()
        except OSError as e:
            if not self.token:
                if isinstance(e, PermissionError):
                    raise PermissionError("Streamlabs is running as administrator: paste its Remote "
                                          "Control token in D6Deck Settings > Streaming") from None
                raise
            return _Remote(self.token)

    def _call(self, method, resource, args=None):
        """One request and its answer. Raises OSError if Streamlabs isn't there."""
        with self.lock:
            if self.conn is None:
                self.conn = self._connect()
            self.next_id += 1
            msg = {"jsonrpc": "2.0", "id": self.next_id, "method": method,
                   "params": {"resource": resource, **({"args": args} if args is not None else {})}}
            try:
                self.conn.send(json.dumps(msg))
                while True:
                    line = self.conn.recv()
                    if not line.strip():
                        continue
                    r = json.loads(line)
                    if r.get("id") == self.next_id:
                        if "error" in r:
                            raise RuntimeError(r["error"].get("message", "Streamlabs error"))
                        return r.get("result")
            except Exception:
                try:
                    self.conn.close()
                except Exception:
                    pass
                self.conn = None
                raise

    def refresh(self):
        got = self._call("getSources", "AudioService") or []
        self.sources = [{"name": str(s.get("name", "")), "muted": bool(s.get("muted")),
                         "resourceId": s.get("resourceId")} for s in got if s.get("resourceId")]

    def run(self):
        while not self.stop_flag:
            # Only keep asking while a Streamlabs key is on screen (asked recently).
            if time.monotonic() - self.asked < 5:
                try:
                    self.refresh()
                    if self.last_err:
                        log("Connected to Streamlabs")
                    self.last_err = None
                except Exception as e:
                    self.sources = None
                    msg = f"{type(e).__name__}: {e}"
                    if msg != self.last_err:
                        log(f"Streamlabs not reachable ({e})" if isinstance(e, PermissionError)
                            else f"Streamlabs not reachable ({msg}) - is it open?")
                        self.last_err = msg
                    time.sleep(2.5)
            time.sleep(0.5)

    def source(self, name):
        """(found, muted) for a key: (False, None) when Streamlabs or the source is missing."""
        self.asked = time.monotonic()
        s = _match(name, self.sources or [])
        return (False, None) if s is None else (True, s["muted"])

    def toggle_mute(self, name):
        self.asked = time.monotonic()
        self.refresh()
        s = _match(name, self.sources or [])
        if s is None:
            raise RuntimeError(f'no Streamlabs audio source called "{name}"')
        self._call("setMuted", s["resourceId"], [not s["muted"]])
        self.refresh()
        return not s["muted"]


# ================================================================= Twitch sign-in and API
def _post_form(url, fields):
    data = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}


def load_token():
    try:
        t = json.loads(TOKEN_PATH.read_text(encoding="utf-8"))
        return t if isinstance(t, dict) and t.get("access_token") else None
    except (OSError, ValueError):
        return None


def save_token(t):
    tmp = TOKEN_PATH.with_name(TOKEN_PATH.name + ".tmp")
    tmp.write_text(json.dumps(t, indent=2), encoding="utf-8")
    os.replace(tmp, TOKEN_PATH)


def login_start(client_id):
    """Step 1 of "Connect Twitch": returns {user_code, verification_uri, device_code,
    interval, expires_in}. The person opens the page and types/approves the code."""
    client_id = str(client_id or "").strip()
    if not client_id:
        raise RuntimeError("Fill in your Twitch Client ID first")
    code, r = _post_form("https://id.twitch.tv/oauth2/device",
                         {"client_id": client_id, "scopes": " ".join(TWITCH_SCOPES)})
    if code != 200 or "device_code" not in r:
        raise RuntimeError(f"Twitch said no: {r.get('message') or code}. Is the Client ID right, "
                           "and is the app set to the Public client type?")
    return r


def login_finish(client_id, start):
    """Step 2: wait until the code is approved, then save the sign-in. Returns the login name."""
    end = time.monotonic() + int(start.get("expires_in", 1800))
    wait = max(1, int(start.get("interval", 5)))
    while time.monotonic() < end:
        time.sleep(wait)
        code, r = _post_form("https://id.twitch.tv/oauth2/token", {
            "client_id": client_id, "scopes": " ".join(TWITCH_SCOPES),
            "device_code": start["device_code"],
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
        if code == 200 and r.get("access_token"):
            t = {"client_id": client_id, "access_token": r["access_token"],
                 "refresh_token": r.get("refresh_token")}
            api = TwitchAPI(t)
            me = api.get("users")["data"][0]
            api.token.update(user_id=me["id"], login=me["login"], display_name=me.get("display_name"))
            save_token(api.token)
            log(f"Connected to Twitch as {me['login']}")
            return me["login"]
        msg = str(r.get("message", ""))
        if msg == "slow_down":
            wait += 5
        elif msg not in ("authorization_pending", ""):
            raise RuntimeError(f"Twitch sign-in stopped: {msg}")
    raise RuntimeError("The code ran out of time. Press Connect Twitch again.")


def logout():
    TOKEN_PATH.unlink(missing_ok=True)


class TwitchAPI:
    def __init__(self, token):
        self.token = dict(token)
        self.lock = threading.Lock()

    def _refresh(self):
        code, r = _post_form("https://id.twitch.tv/oauth2/token", {
            "grant_type": "refresh_token", "refresh_token": self.token.get("refresh_token", ""),
            "client_id": self.token["client_id"]})
        if code != 200 or not r.get("access_token"):
            raise PermissionError("Twitch sign-in expired - press Connect Twitch in Settings again")
        self.token.update(access_token=r["access_token"], refresh_token=r.get("refresh_token"))
        if self.token.get("user_id"):
            save_token(self.token)

    def call(self, method, path, params=None, body=None, _again=True):
        url = "https://api.twitch.tv/helix/" + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": "Bearer " + self.token["access_token"],
            "Client-Id": self.token["client_id"], "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                raw = r.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            if e.code == 401 and _again:
                with self.lock:
                    self._refresh()
                return self.call(method, path, params, body, _again=False)
            try:
                msg = json.loads(e.read() or b"{}").get("message")
            except ValueError:
                msg = None
            raise RuntimeError(f"Twitch: {msg or e.code}")

    def get(self, path, **params):
        return self.call("GET", path, params)


class Twitch(threading.Thread):
    """Your channel's live info from Twitch, checked every 20 seconds while a Twitch key
    is on screen, plus the mod actions."""
    EVERY = 20

    def __init__(self):
        super().__init__(daemon=True, name="twitch")
        self.info = None   # dict once read; None = not signed in / not reachable yet
        self.asked = 0.0
        self.stop_flag = False
        self.wake = threading.Event()
        self.api = None
        self.last_err = None

    def signed_in(self):
        if self.api is None:
            t = load_token()
            if t and t.get("user_id"):
                self.api = TwitchAPI(t)
        return self.api is not None

    def login(self):
        return self.api.token.get("login") if self.signed_in() else None

    def _read(self):
        me = self.api.token["user_id"]
        s = self.api.get("streams", user_id=me).get("data") or []
        f = self.api.get("channels/followers", broadcaster_id=me, first=1)
        c = (self.api.get("chat/settings", broadcaster_id=me).get("data") or [{}])[0]
        latest = (f.get("data") or [{}])[0].get("user_name")
        self.info = {"live": bool(s), "viewers": s[0].get("viewer_count", 0) if s else 0,
                     "followers": f.get("total", 0), "latest_follower": latest,
                     "slow": bool(c.get("slow_mode")), "slow_wait": c.get("slow_mode_wait_time"),
                     "emote": bool(c.get("emote_mode"))}

    def run(self):
        while not self.stop_flag:
            if time.monotonic() - self.asked < 30 and self.signed_in():
                try:
                    self._read()
                    self.last_err = None
                except Exception as e:
                    msg = f"{type(e).__name__}: {e}"
                    if msg != self.last_err:
                        log(f"Twitch info problem ({msg})")
                        self.last_err = msg
                    if isinstance(e, PermissionError):
                        self.api, self.info = None, None
                self.wake.wait(self.EVERY)
            else:
                self.wake.wait(2)
            self.wake.clear()

    def get(self):
        self.asked = time.monotonic()
        if self.info is None:
            self.wake.set()
        return self.info

    def _need(self):
        if not self.signed_in():
            raise RuntimeError("Twitch isn't connected - press Connect Twitch in Settings")
        me = self.api.token["user_id"]
        return {"broadcaster_id": me, "moderator_id": me}

    def _settings(self, body):
        ids = self._need()
        r = self.api.call("PATCH", "chat/settings", ids, body)
        c = (r.get("data") or [{}])[0]
        if self.info is not None:
            self.info.update(slow=bool(c.get("slow_mode")), slow_wait=c.get("slow_mode_wait_time"),
                             emote=bool(c.get("emote_mode")))
        return c

    def toggle_slow(self, seconds=30):
        on = not (self.info or {}).get("slow")
        body = {"slow_mode": on}
        if on:
            body["slow_mode_wait_time"] = max(3, min(120, int(seconds or 30)))
        return bool(self._settings(body).get("slow_mode"))

    def toggle_emote(self):
        on = not (self.info or {}).get("emote")
        return bool(self._settings({"emote_mode": on}).get("emote_mode"))

    def clear_chat(self):
        self.api.call("DELETE", "moderation/chat", self._need())


# ================================================================= Twitch chat (read only)
_TAG_ESC = {r"\s": " ", r"\:": ";", r"\\": "\\", r"\r": "", r"\n": ""}


def _tag_value(v):
    return re.sub(r"\\[s:\\rn]", lambda m: _TAG_ESC[m.group(0)], v)


def parse_irc(line):
    """(tags dict, command, channel, text) from one chat server line."""
    tags = {}
    if line.startswith("@"):
        raw, line = line[1:].split(" ", 1)
        for part in raw.split(";"):
            k, _, v = part.partition("=")
            tags[k] = _tag_value(v)
    prefix = ""
    if line.startswith(":"):
        prefix, line = line[1:].split(" ", 1)
    text = ""
    if " :" in line:
        line, text = line.split(" :", 1)
    parts = line.split()
    cmd = parts[0] if parts else ""
    chan = parts[1] if len(parts) > 1 else ""
    if not tags.get("display-name") and "!" in prefix:
        tags["display-name"] = prefix.split("!", 1)[0]
    return tags, cmd, chan, text


class Chat(threading.Thread):
    """Reads a channel's Twitch chat as an anonymous viewer and keeps the newest lines.
    Deleted messages and cleared chats disappear here too."""

    def __init__(self, channel):
        super().__init__(daemon=True, name="chat")
        self.name = str(channel or "").strip().lstrip("#")   # as typed, for showing
        self.channel = self.name.lower()                       # what Twitch's chat server wants
        self.lines = collections.deque(maxlen=40)  # {"id", "name", "color", "text", "user"}
        self.version = 0
        self.state = "connecting"   # connecting / connected / problem
        self.stop_flag = False
        self.lock = threading.Lock()

    def _changed(self):
        self.version += 1

    def handle(self, line):
        tags, cmd, chan, text = parse_irc(line)
        with self.lock:
            if cmd == "PRIVMSG":
                if text.startswith("\x01ACTION ") and text.endswith("\x01"):
                    text = text[8:-1]
                self.lines.append({"id": tags.get("id"), "name": tags.get("display-name") or "?",
                                   "user": tags.get("user-id"), "color": tags.get("color") or "",
                                   "text": text})
                self._changed()
            elif cmd == "CLEARCHAT":
                uid = tags.get("target-user-id")
                if uid:  # one person timed out / banned: their lines go
                    keep = [m for m in self.lines if m["user"] != uid]
                    self.lines.clear()
                    self.lines.extend(keep)
                else:    # the whole chat was cleared
                    self.lines.clear()
                self._changed()
            elif cmd == "CLEARMSG":
                gone = tags.get("target-msg-id")
                keep = [m for m in self.lines if m["id"] != gone]
                self.lines.clear()
                self.lines.extend(keep)
                self._changed()

    def run(self):
        pause = 2
        while not self.stop_flag:
            if not re.fullmatch(r"[a-z0-9_]{2,25}", self.channel):
                self.state = "no channel"
                self._changed()
                return
            try:
                raw = socket.create_connection(("irc.chat.twitch.tv", 6697), timeout=15)
                sock = ssl.create_default_context().wrap_socket(raw, server_hostname="irc.chat.twitch.tv")
                nick = f"justinfan{random.randint(10000, 99999)}"  # Twitch's anonymous viewer name
                for out in ("CAP REQ :twitch.tv/tags twitch.tv/commands", "PASS SCHMOOPIIE",
                            f"NICK {nick}", f"JOIN #{self.channel}"):
                    sock.sendall((out + "\r\n").encode())
                sock.settimeout(360)  # Twitch pings about every 5 minutes
                buf = b""
                while not self.stop_flag:
                    data = sock.recv(8192)
                    if not data:
                        raise OSError("chat server closed the connection")
                    buf += data
                    while b"\r\n" in buf:
                        one, buf = buf.split(b"\r\n", 1)
                        line = one.decode("utf-8", "replace")
                        if line.startswith("PING"):
                            sock.sendall(("PONG" + line[4:] + "\r\n").encode())
                        elif " 366 " in line or " JOIN #" in line:
                            if self.state != "connected":
                                self.state = "connected"
                                self._changed()
                                log(f"Reading Twitch chat of #{self.name}")
                        else:
                            self.handle(line)
                    pause = 2
            except Exception as e:
                if self.state != "problem":
                    log(f"Twitch chat connection problem ({type(e).__name__}: {e}); retrying")
                self.state = "problem"
                self._changed()
                for _ in range(int(pause * 10)):
                    if self.stop_flag:
                        return
                    time.sleep(0.1)
                pause = min(60, pause * 2)

    def snapshot(self):
        with self.lock:
            return list(self.lines), self.state


# ================================================================= chat across all 15 keys
_NAME_COLORS = [(255, 99, 99), (99, 179, 255), (120, 230, 120), (255, 170, 70), (200, 130, 255),
                (255, 120, 200), (90, 220, 220), (240, 220, 90)]


def _name_color(m):
    c = m.get("color") or ""
    if re.fullmatch(r"#[0-9a-fA-F]{6}", c):
        rgb = tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
        if sum(rgb) < 260:  # too dark to read on black: lighten it
            rgb = tuple(min(255, v + 110) for v in rgb)
        return rgb
    return _NAME_COLORS[sum(map(ord, m.get("name", "?"))) % len(_NAME_COLORS)]


def _wrap(text, fnt, width, first_offset):
    """Split text into lines that fit; the first line starts after the name."""
    words, lines, cur, room = text.split(), [], "", width - first_offset
    for w in words:
        trial = (cur + " " + w).strip()
        if fnt.getlength(trial) <= room or not cur:
            while fnt.getlength(trial) > room and len(trial) > 1 and not cur:  # one huge word
                cut = len(trial)
                while cut > 1 and fnt.getlength(trial[:cut]) > room:
                    cut -= 1
                lines.append(trial[:cut])
                trial, room = trial[cut:], width
            cur = trial
        else:
            lines.append(cur)
            cur, room = w, width
    if cur or not lines:
        lines.append(cur)
    return lines


def draw_chat(cfg, lines, state, channel):
    """The whole 5x3 deck as one picture: newest chat at the bottom."""
    W, H = look.wall_size(cfg)
    img = Image.new("RGB", (W, H), (12, 12, 18))
    d = ImageDraw.Draw(img)
    # Exactly 4 lines per row of keys, so no line of text falls in the gap between keys.
    gap = cfg["image"]["size"] / 4
    size = max(11, int(gap * 0.74))
    fnt = look.font(size, "label_semi")
    bold = look.font(size, "label")
    pad = 5
    if not lines:
        msg = {"no channel": "Set your Twitch channel in D6Deck Settings",
               "connecting": f"Connecting to #{channel} chat...",
               "problem": "Can't reach Twitch chat - retrying",
               }.get(state, f"#{channel} chat is quiet")
        d.text((W / 2, H / 2), msg, font=fnt, fill=(170, 170, 185), anchor="mm")
        return img
    rows = []  # newest last: [(name or None, name colour, text)]
    for m in lines[-20:]:
        name = m["name"] + ":"
        off = bold.getlength(name + " ")
        wrapped = _wrap(m["text"], fnt, W - 2 * pad, off)
        rows.append((name, _name_color(m), wrapped[0], off))
        rows.extend((None, None, t, 0) for t in wrapped[1:])
    slot = 0
    for name, col, text, off in reversed(rows):
        y = H - (slot + 0.5) * gap   # middle of this line's slot
        if y < 0:
            break
        if name:
            d.text((pad, y), name, font=bold, fill=col, anchor="lm")
        d.text((pad + off, y), text, font=fnt, fill=(232, 232, 240), anchor="lm")
        slot += 1
    return img


class ChatWall:
    """Shows Twitch chat across all 15 keys (the "Chat view" key). Works like the screen
    savers: the app ticks it, and any key press goes back to the buttons. Only redraws
    when chat changes, and rests between redraws so key presses are always noticed."""
    wait_ms = 60

    def __init__(self, screen, chat):
        self.screen, self.cfg, self.chat = screen, screen.cfg, chat
        self.seen = {}
        self.shown = {}
        self.drawn = None
        self.rest_until = 0.0

    def brightness(self):
        return int(self.cfg.get("brightness", 70))

    def _draw(self):
        t0 = time.monotonic()
        lines, state = self.chat.snapshot()
        self.drawn = self.chat.version
        tiles = look.slice_wall(draw_chat(self.cfg, lines, state, self.chat.name), self.cfg, self.seen)
        if len(self.seen) > 600:
            self.seen.clear()
        for pos, jpeg in tiles.items():
            if self.shown.get(pos) is not jpeg:
                self.screen.put(pos, jpeg)
                self.shown[pos] = jpeg
        self.screen.flush()
        self.rest_until = time.monotonic() + max(0.25, time.monotonic() - t0)

    def start(self):
        self._draw()

    def tick(self, now):
        if now >= self.rest_until and self.chat.version != self.drawn:
            self._draw()
