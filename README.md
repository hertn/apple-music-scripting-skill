<p align="center">
  <img src="docs/icon.svg" width="88" height="88" alt="Apple Music Scripting icon: a white music note on a teal-to-blue rounded square">
</p>

<h1 align="center">Apple Music Scripting</h1>

<p align="center">
  An agent skill for changing a local Apple Music library by script without losing it.
</p>

<p align="center">
  <a href="https://github.com/hertn/apple-music-scripting-skill/releases/latest"><img src="https://img.shields.io/github/v/release/hertn/apple-music-scripting-skill?style=flat&amp;labelColor=15181e&amp;color=2b6cb0" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/platform-macOS-2b6cb0?style=flat&amp;labelColor=15181e" alt="Platform: macOS">
  <img src="https://img.shields.io/badge/agent-skill-2b6cb0?style=flat&amp;labelColor=15181e" alt="Agent skill">
  <a href="https://github.com/hertn/apple-music-scripting-skill/blob/main/LICENSE"><img src="https://img.shields.io/github/license/hertn/apple-music-scripting-skill?style=flat&amp;labelColor=15181e&amp;color=blue" alt="License"></a>
  <a href="https://ko-fi.com/hertn"><img src="https://img.shields.io/badge/support-%E2%9D%A4%20Ko--fi-ff5e5b?style=flat&amp;labelColor=15181e&amp;logo=kofi&amp;logoColor=white" alt="Support on Ko-fi"></a>
</p>

AI agents are good at writing JXA and AppleScript for Music.app: retagging albums, rebuilding
playlists, moving thousands of MP3s into a clean folder layout. Music.app is less forgiving than it
looks. It can **silently stop saving** while still answering every script, and a force-quit then
rolls the library back hours. This skill gives the agent the safety rules, the hard-won facts, a
restore recipe and four small scripts, so a big cleanup doesn't end with a lost library.

It comes from a real reorganisation of a 14,000-song library, including the evening it went wrong
and the snapshot that brought it all back.

## Install

### With the skills CLI

```bash
npx skills add hertn/apple-music-scripting-skill
```

This works for Claude Code, Codex, Cursor and the other agents the [skills CLI](https://skills.sh)
supports. Add `-g` to install it for your user instead of one project.

### Claude Code, by hand

```bash
git clone https://github.com/hertn/apple-music-scripting-skill.git ~/.claude/skills/apple-music-scripting
```

The skill loads by itself before any bulk Music.app change, and is also available as
`/apple-music-scripting`.

### Other agents

Point your rules file (`AGENTS.md`, `.cursorrules`, `GEMINI.md` or similar) at `SKILL.md`, and tell
the agent to follow it before scripting Music.app.

## Use it

Ask your agent things like:

- *"Retag these compilations in Music and fix the track numbers"*
- *"Move my MP3s into Artist/Album folders and keep every playlist working"*
- *"Put my playlists into folders by genre"*
- *"Finder shows old playlists when I sync my iPhone. Why?"*
- *"Music won't quit. Is it safe to force-quit?"*
- *"Is this 'VA - Summer Hits (2022)' folder a real album or a saved playlist?"*

## What it covers

1. **Safety rules:** snapshot before every big change; check that `Library.musicdb` was actually
   saved; never force-quit a Music that has stopped saving without a fresh snapshot; never re-point
   files in bulk with `set location` (it crashed Music's saving); one job at a time with bounded
   waits.
2. **Facts that are not obvious:** empty playlists throw `-1728`; folders can share a name with a
   playlist; scripts cannot move a playlist out of a folder; playlist deletes can report `-1708`
   and still work; tags come back in NFD Unicode; Finder's device sync reads only the saved
   library; leave Store purchases alone.
3. **Restore from a snapshot:** rebuild tracks, tags, playlists and folders in a safe order, then
   prove the result with a clean quit and a diff.
4. **Real album or download folder:** check against Deezer, iTunes Search and Discogs before
   turning a folder into an album.

## What's inside

```text
apple-music-scripting-skill/
├── SKILL.md                    # The skill: safety rules, facts, restore recipe, album check
└── scripts/
    ├── snapshot.js             # Full library snapshot: tracks, tags, locations, playlists, folders
    ├── check_saved.sh          # When Music last saved its library
    ├── rebuild_playlist.js     # Set a playlist to exactly these songs, in order, and check it
    └── folders.applescript     # Make folders and move playlists into them
```

```bash
osascript -l JavaScript scripts/snapshot.js ~/music-snapshot.json
sh scripts/check_saved.sh
osascript -l JavaScript scripts/rebuild_playlist.js "Road Trip" ids.json
osascript scripts/folders.applescript folders.tsv    # lines: folder<TAB>playlist
```

Scripts that control Music ask for macOS Automation permission the first time.

## Limits

- Written for Music.app on macOS with a local library (files on disk). Apple Music streaming and
  iCloud Music Library tracks are not covered.
- Smart playlists can't be created or edited by script; they can only be moved into folders.
- Always test on a copy, or with a snapshot ready.

## Support

Apple Music Scripting is free and open source. If it saved your library, you can
[buy me a coffee on Ko-fi](https://ko-fi.com/hertn).

## License

MIT. Not affiliated with or endorsed by Apple. Apple Music and Music.app are trademarks of Apple Inc.
