-- osascript set_artwork.applescript art.tsv covers-dir log-file
-- art.tsv lines: persistentID <TAB> image file name. Replaces each track's artwork (written into the file by Music).
-- Tracks are found by persistent ID, never by list index. Same image on consecutive lines is read once.
on run argv
	set tsv to paragraphs of (read (POSIX file (item 1 of argv)) as «class utf8»)
	set dir to item 2 of argv
	set logf to item 3 of argv
	set n to 0
	set bad to 0
	set lastName to ""
	set pic to missing value
	set AppleScript's text item delimiters to tab
	repeat with ln in tsv
		set ln to contents of ln
		if (count of text items of ln) is 2 then
			set p to text item 1 of ln
			set f to text item 2 of ln
			try
				if f is not lastName then
					set pic to read (POSIX file (dir & "/" & f)) as JPEG picture
					set lastName to f
				end if
				tell application "Music"
					set t to (first file track of library playlist 1 whose persistent ID is p)
					if (count of artworks of t) > 0 then delete artworks of t
					set data of artwork 1 of t to pic
				end tell
				set n to n + 1
			on error
				set bad to bad + 1
			end try
			if (n + bad) mod 250 is 0 then do shell script "echo " & n & " " & bad & " > " & quoted form of logf
		end if
	end repeat
	do shell script "echo done " & n & " " & bad & " > " & quoted form of logf
	return "set " & n & ", failed " & bad
end run
