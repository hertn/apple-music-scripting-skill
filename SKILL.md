---
name: apple-music-scripting
description: Safely change a local Apple Music (Music.app, macOS) library by script, using JXA or AppleScript to edit tags, playlists, folders, file locations, and to clean up or reorganise a library. Use before any bulk edit of Music.app. It covers Music silently stopping saving, how to snapshot and restore the library, and scripting errors that are misleading.
---

# Apple Music library scripting, safely

These are lessons from reorganising a ~14,000-song local library (MP3s on an external drive) through Music.app scripting.
Most of them were learned the hard way. Follow the **safety rules** first; the rest is reference.

## Safety rules

1. **Snapshot before every big change** with `scripts/snapshot.js`. It saves every track (tags, location, play count, rating)
   and every playlist (kind, smart, folder, track IDs in order) to one JSON file. It is the only way back:
   Music has no undo for scripted changes, and a deleted playlist is gone.
2. **Check that Music actually saved.** Run `scripts/check_saved.sh` before and after a job. Music writes
   `~/Music/Music/Music Library.musiclibrary/Library.musicdb` within seconds to minutes of a change. If the time does not
   move, Music has **silently stopped saving**. It still answers every script and looks normal, but everything since its
   last save exists only in memory. Signs: *Quit* is greyed out or ignored, and Finder's device sync shows old playlists.
3. **Never force-quit Music while it is in that state without a fresh snapshot.** It reopens from the last save, and
   every later change is lost: file locations, tags, playlists, folders. With a snapshot you can rebuild it all (see Restore).
4. **Never bulk-`set location`.** Re-pointing thousands of tracks with `set location of t to POSIX file …` crashed a
   Music thread. `sample <pid>` showed `SOME_OTHER_THREAD_SWALLOWED_AT_LEAST_ONE_EXCEPTION`, and from then on Music
   never saved again. To re-point a track: delete it from the library (the file stays on disk), add the file again
   (`app.add(Path(f))` returns the new track; read its `persistentID()`), then put the new ID into its playlists.
   Restart Music after any large job, and check rule 2.
5. **Run one job at a time, and bound every wait.** Long JXA calls can block for minutes. Give each call a timeout,
   and never start a second job while one is running.

## Facts that are not obvious

- **Moving files:** Music does not follow a file moved on disk. Plan moves so each track is re-added, or move files with
  Music's own organising, or re-add in small batches and restart Music afterwards.
- **Tags:** edits through Music are written into the file. A track re-added from a file gets the file's tags, which may differ
  from what Music showed, so re-apply tags from the snapshot after re-adding.
- **Unicode:** paths and tags can come back NFD (decomposed). NFC-normalise both sides before comparing text.
- **Empty playlists:** `playlist.tracks.persistentID()` throws **-1728 "Can't get object"** on an empty playlist. Seed a new
  playlist with its first song, then rebuild it (`scripts/rebuild_playlist.js` does this).
- **Folders:** folders are user playlists with `specialKind() == "folder"`. A folder can share a name with a playlist
  (a "Rock" folder holding a "Rock" playlist). Any lookup by name must also check `specialKind() == "none"` (and `!smart()`
  when you mean a normal playlist).
  - Making a folder and moving a playlist in: AppleScript `make new folder playlist`, then `move p to f`
    (`scripts/folders.applescript`).
  - Scripting **cannot move a playlist out of a folder**. `move … to source 1` and similar calls do nothing and raise no error.
    The user has to drag it out. Loose playlists are always listed below the folders.
  - `p.parent().name()` gives a playlist's folder, and throws when it has none (catch it).
- **Order:** Music always sorts playlists A–Z (folders first). There is no manual order; use folders or name prefixes.
- **Misleading delete errors:** deleting a playlist can return **-1708 "Message not understood"** even though it worked.
  List the playlists again before retrying.
- **Speed:** `library.tracks.whose({persistentID: x})[0]` is fine per track. For thousands of tag edits, look up
  `database ID`s once and address `track id N of library playlist 1` in one AppleScript loop.
- **Store purchases** (`.m4a` under `~/Music/Music/Media`): leave them alone. Converting or moving them causes re-downloads
  and duplicates.
- **Smart playlists** cannot be created or edited by script (no rule access). They can be moved into folders, and they
  update by themselves.
- **Finder sync:** Finder's iPhone/iPad sync reads the *saved* library. Stale playlists in Finder mean Music has not
  saved (rule 2). Ejecting the device in Finder does not make a stuck Music save.

## Restore from a snapshot

Compare a fresh snapshot with the saved one, then repair in this order:

1. **Tracks:** add back any whose ID is missing. If a track points at the wrong file, delete it and add the right file
   (never `set location`). Keep a map from old ID to new ID.
2. **Tags:** for each field that differs, write the snapshot value. Check the current value first, so a stale list
   cannot overwrite newer edits.
3. **Playlists:** rebuild each normal playlist from the snapshot IDs, mapped through step 1, and check that the result
   equals the list exactly. **Only after every rebuild checks out**, delete the playlists that are not in the snapshot.
4. **Folders:** move each playlist into its folder from the snapshot.
5. **Prove it:** quit Music cleanly, check that `Library.musicdb` got a new time, reopen Music, snapshot again, and diff
   with the original. Expect zero differences, apart from smart playlists, which recompute themselves.

## Finding real albums vs. download folders

A folder called "VA - Something (2022)" is not always a real album; many are saved streaming playlists. To check:

- Search **Deezer** (`api.deezer.com/search/album?q=`, no key needed) and compare the tracklist (count and order).
- Also try **iTunes Search** (`itunes.apple.com/search?entity=album`) and **Discogs** (needs a token).
- If no release matches but a Spotify playlist covers most of the songs, it is a playlist: keep it as a playlist and file
  each song under its real album.

## Scripts

- `scripts/snapshot.js`: `osascript -l JavaScript snapshot.js out.json`
- `scripts/check_saved.sh`: shows when Music last saved the library
- `scripts/rebuild_playlist.js`: `osascript -l JavaScript rebuild_playlist.js "Name" ids.json` sets the playlist to exactly
  these songs in this order (creates it if missing), and checks the result
- `scripts/folders.applescript`: `osascript folders.applescript map.tsv` (lines of `folder<TAB>playlist`); makes missing
  folders and moves each playlist into its folder
