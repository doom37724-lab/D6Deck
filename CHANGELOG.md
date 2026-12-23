# What's new in D6Deck

Every update that goes on GitHub is listed here, newest first.
Downloads are on the [Releases page](https://github.com/doom37724-lab/D6Deck/releases).

## 1.7.0 – 23 December 2026

### Added
- **Driftdock keys:** control the [Driftdock](https://github.com/doom37724-lab/Driftdock) app (0.6 or newer)
  from the deck: open its pages, switch its graphics and desktop picture, and turn one app, like
  Discord, up or down. Live keys show the weather, the graphics and how loud an app is.
  If Driftdock is closed, pressing one of these keys opens it.

## 1.6.0 – 21 December 2026

### Added
- **Timer key:** tap it to start a countdown (1 to 180 minutes, you choose), tap again to stop it.
  The key shows the time left, and it rings on any page when it is done. New setups have a
  10-minute one on page 4. In the key editor it is the **Timer** live info key.
- **Pages that open by themselves:** choose an app for a page, and the deck shows that page when
  the app comes to the front, then goes back when you leave it. In the settings window, open a
  page without clicking a key. If you turn the page yourself, the deck stays where you put it.

## 1.5.0 – 19 December 2026

### Added
- **Check for updates:** a new button at the bottom of Settings tells you if a newer D6Deck is on
  GitHub and opens the download page. It only looks when you press it.

## 1.4.2 – 19 December 2026

### Fixed
- **Chat view is readable on the real keys:** words no longer get cut by the gaps between keys,
  and the white smears on the left edge of the keys are gone. Names now have their own column
  of keys on the left, with the messages next to them.

## 1.4.1 – 12 December 2026

### Fixed
- The Twitch channel name keeps its capitals.

## 1.4.0 – 11 December 2026

### Added
- **Stream page** (a new page 5) for streaming on Twitch with Streamlabs Desktop:
  - **Chat view:** your Twitch chat fills all 15 keys like one big screen, newest at the
    bottom, in each chatter's colour. Deleted messages and cleared chat disappear. Any key
    goes back. Reading chat needs only your channel name, no sign-in.
  - **Streamlabs mute keys:** mute or unmute a Streamlabs source (mic, PC audio...), with the
    key showing ON AIR or MUTED. Works with Streamlabs run as administrator through its
    Remote Control token, or with no setup when it isn't.
  - **Twitch keys:** LIVE / offline and viewer count, follower count and newest follower,
    slow mode and emote-only on/off, and clear chat (press twice). These need a free Twitch
    app Client ID and one "Connect Twitch" in Settings.
- **Streaming card** in the settings window for the channel name, Streamlabs token and
  Twitch connection, plus the new keys and actions in the key editor.

## 1.3.0 – 11 December 2026

### Added
- **Keys go dark when the PC's screen turns off**, and light up again when it comes back or
  you press a key. Turn this off with `"dark_when_screen_off": false` in config.json.
- **A watchdog:** if D6Deck ever gets stuck for a minute, it writes down where in
  d6deck.log and restarts itself.
- **Keep-alive:** D6Deck sends the D6 a small "still here" message every 10 seconds, like other
  apps for this kind of deck. Turn it off with `"keep_alive": false` if it causes trouble.
- The log now says when the D6 has been missing for a while (every 10 minutes) and when it
  comes back.

### Changed
- **Game Mode also quits Roblox** when it's hiding in the system tray (newer Roblox starts itself
  in the tray after Windows starts). If you're actually playing Roblox, Game Mode leaves it alone.
- Key actions (opening apps, web pages, shortcuts, Spotify like) and volume now run on helper
  threads, so a slow app or an admin prompt can't freeze the deck.
- Web link keys only open real links (https://, app links like obsidian://). A bare
  "www.site.com" still works; file paths need an "open app" key.
- Needs hidapi 0.14 or newer (older ones could wait forever on a stuck D6).

### Fixed
- **Deck stuck after the PC wakes up:** D6Deck now reconnects to the D6 fresh after sleep,
  even when Windows doesn't say it woke up.
- A cancelled shutdown no longer leaves the deck dark.
- Sleep and wake news arriving close together can't overwrite each other any more.
- The Spotify keys recover if Windows' media service stops answering, instead of freezing on
  an old song.
- Settings files are saved safely, so a crash mid-save can't leave them broken. A damaged
  state.json or config.json no longer stops D6Deck starting.
- If buttons.json is damaged, the settings window now says so and keeps a copy of it, instead
  of quietly showing the default buttons.
- Picking the screen saver file that's already in use no longer deletes it.
- Restart in the settings window could leave D6Deck not running if the old copy was slow to close.

## 1.2.0 – 18 November 2026

### Added
- **Game Mode key** (page 4): press it twice to close the apps eating your memory before you play.
  It closes open apps using over 150 MB the polite way (like clicking their X, so anything
  unsaved still asks first), and fully quits tray apps that hog memory: LM Studio (whose AI
  model sits in your graphics card) and CurseForge. It never closes Windows, D6Deck, Claude,
  Steam and other game launchers, Discord, Spotify or OBS. Shows "Closed 3" (or "All clear")
  when done.
- **No more frozen deck when the PC turns off:** D6Deck now hears Windows shutting down or
  going to sleep and puts the D6 to sleep first. It wakes again when the PC wakes, or when you
  press any key.
- **Picture for when the PC is off:** save one of your own still pictures inside the D6 itself
  (Settings → screen saver section). It shows when the D6 starts up without D6Deck running.
  Still pictures only (PNG, JPG or BMP). The keys go dark for about 10 seconds while it saves,
  so don't unplug the D6 then.
- New commands: `offscreen <picture>` and `pretend-off` (tests the shutdown handling without
  shutting down).
- `--version` shows which version you have, and the log says it on every start.

### Fixed
- **Blue line on the edge of every key.** The D6 smears colour on pictures that aren't a whole
  number of 16-pixel blocks, and keys are 85 pixels. Key pictures are now padded to 96 pixels
  behind the scenes. (A very faint line may remain; that one comes from the D6's screen itself.)

### Removed
- Nothing.

## 1.1.0 – 17 November 2026

Not released on its own; it's included in the 1.2.0 download.

### Added
- **Page 4 – Obsidian notes:** open your vault, today's daily note, a new note, search, the
  Inbox note, and "Clip It", which adds whatever text you copied to the Inbox without opening
  Obsidian.
- Security policy (SECURITY.md) with private vulnerability reporting.

### Changed
- Tidier README with tips and a file list.

## 1.0.0 – 16 November 2026

The first release.

- Three pages of keys: music (Spotify cover, song, time, volume knob, Discord mute), PC (stats,
  apps, screenshot, brightness, screen off, lock) and fun (meters, stopwatch, mini-games and toys).
- Smooth animations, 4 looks, screen savers (including your own picture or GIF across all keys).
- Settings window, smart app finding, waits for the deck to be plugged in, live reload.
- One-file `D6Deck.exe`, no Python needed.
