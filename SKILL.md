---
name: apple-music-scripting
description: Safely change and organise a local Apple Music (Music.app, macOS) library by script (JXA or AppleScript). Use whenever the user wants to clean up, retag, rename, reorganise or de-duplicate their music library or MP3 folder, fix genres, years, album names or track numbers, find or fix album art and covers, merge albums that show twice, move music files, or build, fix or sort playlists and playlist folders. Also use when Music won't quit, Finder or iPhone sync shows old playlists, or a Music script fails with an odd error. It covers the safety rules (snapshot, Music silently stopping saving, restore), a default folder layout and file naming scheme, where to get metadata and album art, and misleading scripting errors.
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

## Organising a library: the default workflow

When the user asks to clean up or organise their library, work in this order. Each step is a separate job with its own
snapshot and check (rule 2). Ask before deleting anything. If the user already has a scheme, follow theirs; the layout
and names below are the default.

1. **Snapshot** (`scripts/snapshot.js`) and keep it next to the music, for example in a `music-library-backup` folder.
   Also keep an undo file for every batch: `[persistentID, field, old value, new value]`.
2. **Albums:** decide which folders are real albums (see *Real albums vs. download folders* below). Songs from a
   download folder or saved playlist get their real album, album artist and track number; the folder becomes a playlist.
3. **Tags:** fix titles, artists, albums and track numbers from the sources below (`scripts/apply_tags.js`). Address every track by persistent ID,
   never by list position: Music re-sorts after a rename, and later writes land on other songs.
4. **Years:** use the first release year. iTunes Search is the best source. Only ever move a year earlier, never later
   (Deezer often returns a reissue year).
5. **Genres:** exactly one genre per song from one fixed list with two levels at most (a main genre and its
   sub-genres, such as House and Deep House). No lists like `Rock;Pop` (Music and iPods can't use them), and no fake
   genres like a country name or "Ballad". Look each artist or album up; never collapse genres by renaming words.
   Moving a song to a different main genre needs two sources to agree; otherwise check by hand.
6. **Album art:** see *Album art* below.
7. **Duplicates:** a duplicate is the same artist and title **and** the same recording. Compare the audio (a short
   fingerprint), not only the length. Live versions, remasters, re-recordings and medleys are different songs: keep
   them. Between real copies, keep the one on the artist's own studio album over a compilation.
8. **Files and folders:** rename and move files into the layout below. Re-point Music to the new paths (rule 4), then
   check that **no track has a missing file**.
9. **Albums that show twice:** see *Album shown twice* below.
10. **Playlists:** check each playlist against the snapshot. Export every manual playlist as an `.m3u8` with relative
    paths, so the folder works without Music.
11. **Verify:** zero missing files, playlists equal the plan, `check_saved.sh` shows a fresh save, and a few songs play.

### Folder layout and file names (default)

```text
MP3/
├── <Genre>/
│   └── <Artist>/
│       ├── <Album> (<Year>)/          an album with more than half of its tracks in the library
│       │   ├── 01 - <Title>.mp3
│       │   └── 2-01 - <Title>.mp3     disc 2 of a multi-disc album
│       └── <Artist> - <Title>.mp3     singles, and songs from albums with half or fewer of their tracks
│   └── Various Artists/<Album> (<Year>)/   compilations: NN - <Artist> - <Title>.mp3
├── Playlists/<Playlist>.m3u8          relative paths
└── _Not in Apple Music/               audio files Music doesn't know about
```

- **Album folder** only when more than half of the album's numbered tracks are in the library (at least 2 songs);
  otherwise its songs go straight into the artist folder.
- **Genre folder:** the folder the artist already lives in, otherwise the artist's main genre.
- `scripts/plan_layout.py` writes this plan (moves nothing) so it can be checked first.
- **Artist:** the album artist. Compilations use `Various Artists`, never `VA`.
- **Album folder:** `Album Name (2009)`, the year in brackets after the name.
- **File names must match the tags.** When a tag fix shows a file name is wrong, rename the file too.
- Replace characters that FAT and exFAT drives refuse (`/ \ : * ? " < > |`) with `-` or remove them. Keep accents.
  Compare names NFC-normalised.
- Store purchases (`.m4a` in `~/Music/Music/Media`) stay where they are.
- On exFAT drives, removing junk files and empty folders can break Music's links to files that did not move. Check the
  missing-file count after **any** folder change and re-point the missing tracks.

### Where metadata comes from

| Source | Key needed | Use it for |
|---|---|---|
| Deezer API (`api.deezer.com/search`) | no | albums, tracklists, track numbers, album and song covers |
| iTunes Search API (`itunes.apple.com/search`) | no | first release years, album names, covers |
| Discogs API | free token | genres and styles, hard-to-find and regional releases, covers |
| MusicBrainz | no (send a User-Agent) | genres only; its titles and album names are often wrong for tagging |
| Cover Art Archive | no | covers by MusicBrainz release ID |
| Local record-shop sites | no | regional releases the databases lack (ask the user for one) |

Match on artist **and** title, with accents and case folded. A hit on the title alone is often a different song or a
cover version. Last.fm's API is no longer free; don't use it.

### Album art

`scripts/find_covers.py` does steps 1 and 3 and writes `art.tsv` for `scripts/set_artwork.applescript`.

1. Per album: try Deezer, then Cover Art Archive, then iTunes Search, then Discogs. Take the first exact
   artist + album match. iTunes artwork URLs can be resized (`100x100bb` to `600x600bb`).
2. Songs without a real album: search Deezer by track, and prefer the artist's own album cover over a "Hits" compilation.
3. Before writing, skip songs whose embedded image already looks the same (a perceptual hash such as dHash, distance
   ≤ 10 of 64). This saves most of the writes.
4. Write art with **AppleScript by persistent ID**: `set data of artwork 1 of t to (read file … as picture)`. Copying
   `artworks[0].data` in JXA fails. Music embeds the image in the MP3 itself. Speed is about 250 songs a minute.
5. Songs with no cover anywhere: use one shared placeholder image the user picks. Don't invent artwork.
6. Look at every proposed replacement before applying it. Loose matches often return the wrong recording, a CD case
   photo or a scan of another release.

### Album shown twice

Music sometimes shows one album as two tiles even though every tag matches. Its internal grouping is stale.
Fix (`scripts/regroup.js`): set the album name of **all** songs of that album to a temporary name, then set them all back (changing one song at
a time does nothing). If a song still shows alone with "Show Complete Album", do the same for that one song, with a
few seconds' pause before restoring. Music's scripting reports artwork even for blank tiles, so check the Albums view
with a screenshot.

### Real albums vs. download folders

A folder called "VA - Something (2022)" is not always a real album; many are saved streaming playlists or download
packs. To check:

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
- `scripts/apply_tags.js`: `osascript -l JavaScript apply_tags.js changes.json` with `[[persistentID, {field: value}], …]`;
  finds each track by persistent ID and checks the write landed on the right song
- `scripts/find_covers.py`: `uv run --with pillow --with mutagen find_covers.py snapshot.json covers-dir` finds a cover
  per album (Deezer, Cover Art Archive, iTunes, Discogs with `DISCOGS_TOKEN`), skips songs that already have the same
  picture, writes `art.tsv`
- `scripts/set_artwork.applescript`: `osascript set_artwork.applescript art.tsv covers-dir log.txt` embeds the covers,
  by persistent ID
- `scripts/plan_layout.py`: `python3 plan_layout.py snapshot.json /path/to/MP3 plan.json` plans the default folder
  layout and file names; moves nothing
- `scripts/regroup.js`: `osascript -l JavaScript regroup.js progress.txt "Album"` fixes an album shown twice (no album
  name = every album)
