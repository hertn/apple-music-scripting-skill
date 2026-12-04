#!/bin/sh
# Prints when Music last saved its library. Run before and after a big change:
# if the time does not move within a few minutes of a change, Music has stopped saving (see SKILL.md).
DB="$HOME/Music/Music/Music Library.musiclibrary/Library.musicdb"
stat -f "Library.musicdb saved: %Sm" "$DB"
pgrep -x Music >/dev/null && echo "Music running" || echo "Music not running"
